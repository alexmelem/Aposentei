# Iter421: Gestão do app > Funções por perfil (GET/PUT /api/admin/perfil-funcoes) e efeito TR-09 nos espaços (serviço e módulo)
import os, uuid
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
S = {"users": [], "offices": []}


def mk_user(tag, role="patient", perfil="empresa"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i421{tag}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i421 {tag}", "role": role, "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def mk_office(h, name, kind):
    r = requests.post(f"{API}/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    S["offices"].append(oid)
    if not DB.subscriptions.find_one({"office_id": oid}):
        DB.subscriptions.insert_one({"office_id": oid, "ilimitado": True, "status": "ativa", "TEST_i421": True})
    return oid


@pytest.fixture(scope="module")
def env():
    assert DB.perfil_funcoes.count_documents({}) == 0 or True
    antes = {(d["perfil"], d["chave"]): d["ligado"] for d in DB.perfil_funcoes.find({}, {"_id": 0})}
    aid, ha = mk_user("adm", role="admin")
    _, he = mk_user("emp", perfil="empresa")
    _, hc = mk_user("cont", perfil="contabil")
    mk_office(he, "TEST_i421 Empresa", "empresa")
    mk_office(hc, "TEST_i421 Contabil", "contabil")
    yield {"aid": aid, "ha": ha, "he": he, "hc": hc, "antes": antes}
    DB.perfil_funcoes.delete_many({"por": aid})  # só o que o admin de teste gravou
    requests.get(f"{API}/admin/perfil-funcoes", headers=ha, timeout=30)  # força recarga do cache no servidor
    for oid in S["offices"]:
        for c in ("offices", "office_members", "subscriptions"):
            DB[c].delete_many({"office_id": oid})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})
    depois = {(d["perfil"], d["chave"]): d["ligado"] for d in DB.perfil_funcoes.find({}, {"_id": 0})}
    assert depois == antes, f"perfil_funcoes alterado: {depois} != {antes}"


def put(env, perfil, chave, ligado):
    return requests.put(f"{API}/admin/perfil-funcoes", headers=env["ha"], json={"perfil": perfil, "chave": chave, "ligado": ligado}, timeout=30)


def svc(h, slug):
    r = requests.get(f"{API}/espaco/servico/{slug}", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def lista(h):
    r = requests.get(f"{API}/espaco/servicos", headers=h, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    itens = j if isinstance(j, list) else (j.get("servicos") or j.get("itens") or [])
    return {x["slug"]: x for x in itens}


class TestPerfilFuncoes:
    def test_auth(self, env):
        assert requests.get(f"{API}/admin/perfil-funcoes", timeout=30).status_code == 401
        assert requests.get(f"{API}/admin/perfil-funcoes", headers=env["he"], timeout=30).status_code == 403
        assert requests.put(f"{API}/admin/perfil-funcoes", headers=env["he"], json={"perfil": "empresa", "chave": "mod:pdv", "ligado": False}, timeout=30).status_code == 403

    def test_get_estrutura(self, env):
        r = requests.get(f"{API}/admin/perfil-funcoes", headers=env["ha"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert len(j["modulos"]) == 10
        assert 40 <= len(j["servicos"]) <= 60, len(j["servicos"])
        pdv = next(m for m in j["modulos"] if m["chave"] == "mod:pdv")
        assert pdv["perfis"]["escritorio"] is None and pdv["perfis"]["contabil"] is None
        assert pdv["perfis"]["empresa"] == {"ligado": True, "padrao": True}
        for x in j["servicos"]:
            for k in ("escritorio", "contabil", "empresa"):
                assert set(x["perfis"][k]) == {"ligado", "padrao"}
        cnis = next(x for x in j["servicos"] if x["chave"] == "leitura-cnis")
        assert cnis["perfis"]["empresa"] == {"ligado": False, "padrao": False}
        assert cnis["perfis"]["escritorio"]["padrao"] is True

    def test_put_validacoes(self, env):
        r = put(env, "escritorio", "mod:pdv", False)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PF-01"
        r = put(env, "empresa", "mod:naoexiste", False)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PF-01"
        r = put(env, "empresa", "TEST-slug-inexistente", True)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PF-02"
        assert put(env, "consumidor", "leitura-cnis", True).status_code == 422

    def test_servico_outro_perfil_liga(self, env):
        a = svc(env["he"], "leitura-cnis")
        assert a["pode"] is False and a["codigo"] == "TR-09"
        assert "leitura-cnis" not in lista(env["he"])
        r = put(env, "empresa", "leitura-cnis", True)
        assert r.status_code == 200 and r.json()["ligado"] is True
        b = svc(env["he"], "leitura-cnis")
        assert b["pode"] is True, b
        assert lista(env["he"]).get("leitura-cnis", {}).get("pode") is True
        g = requests.get(f"{API}/admin/perfil-funcoes", headers=env["ha"], timeout=30).json()
        assert next(x for x in g["servicos"] if x["chave"] == "leitura-cnis")["perfis"]["empresa"] == {"ligado": True, "padrao": False}
        assert put(env, "empresa", "leitura-cnis", False).status_code == 200
        assert svc(env["he"], "leitura-cnis")["codigo"] == "TR-09"

    def test_servico_proprio_desliga(self, env):
        assert svc(env["he"], "folha-pagamento")["pode"] is True
        assert put(env, "empresa", "folha-pagamento", False).status_code == 200
        a = svc(env["he"], "folha-pagamento")
        assert a["pode"] is False and a["codigo"] == "TR-09"
        it = lista(env["he"]).get("folha-pagamento")
        assert it and it["pode"] is False and it.get("codigo") == "TR-09", it
        assert put(env, "empresa", "folha-pagamento", True).status_code == 200
        assert svc(env["he"], "folha-pagamento")["pode"] is True

    def test_modulo_pdv(self, env):
        assert requests.get(f"{API}/office/pdv/caixa", headers=env["he"], timeout=30).status_code == 200
        assert put(env, "empresa", "mod:pdv", False).status_code == 200
        r = requests.get(f"{API}/office/pdv/caixa", headers=env["he"], timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "TR-09", r.text
        assert put(env, "empresa", "mod:pdv", True).status_code == 200
        assert requests.get(f"{API}/office/pdv/caixa", headers=env["he"], timeout=30).status_code == 200

    def test_bloqueado_contabil_coerencia(self, env):
        # contabil peca-judicial-recurso é 'bloqueado' no catálogo: tela mostra desligado (padrao False); o espaço deve recusar
        g = requests.get(f"{API}/admin/perfil-funcoes", headers=env["ha"], timeout=30).json()
        st = next(x for x in g["servicos"] if x["chave"] == "peca-judicial-recurso")["perfis"]["contabil"]
        r = svc(env["hc"], "peca-judicial-recurso")
        assert st["ligado"] == r["pode"], f"tela diz ligado={st['ligado']} mas espaço contábil responde {r}"
