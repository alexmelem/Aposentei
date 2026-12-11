# Iter241: CRM com dois funis (captação/trabalho) + reteste das correções da iter240 (bloqueio no login, 404 créditos, tarefas do membro no detalhe)
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
sys.path.insert(0, "/app/backend")
import jwt  # noqa: E402

OWNER_OFFICE = "of_a9afc3c07a08"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code} {r.text[:200]}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def ctx():
    owner = _login("test_owner_desat@exemplo.com", "Teste123!")
    admin = _login("equipe@inssfacil.com", "EquipeINSS2026")
    tag = uuid.uuid4().hex[:6]
    mem_uid, oth_uid, blk_uid = f"user_TEST_m{tag}", f"user_TEST_o{tag}", f"user_TEST_b{tag}"
    now = datetime.now(timezone.utc)
    for uid, nm in ((mem_uid, "TEST_Membro"), (oth_uid, "TEST_Outro"), (blk_uid, "TEST_Bloq")):
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": nm, "role": "patient", "ai_credits": 2, "created_at": now})
    db.office_members.insert_one({"office_id": OWNER_OFFICE, "user_id": mem_uid, "email": f"{mem_uid.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": now})
    oth_off = f"of_TEST_{tag}"
    db.offices.insert_one({"office_id": oth_off, "name": "TEST_Outro escritório", "kind": "escritorio", "owner_user_id": oth_uid, "active": True, "created_at": now, "crm_ativo_ate": now + timedelta(days=1)})
    db.office_members.insert_one({"office_id": oth_off, "user_id": oth_uid, "email": "x@x.com", "role": "proprietario", "status": "ativo", "created_at": now})
    data = {"owner": owner, "admin": admin, "mem": _tok(mem_uid), "oth": _tok(oth_uid), "blk": _tok(blk_uid),
            "mem_uid": mem_uid, "oth_uid": oth_uid, "blk_uid": blk_uid, "oth_off": oth_off, "clients": [], "tarefas": []}
    yield data
    db.office_clients.delete_many({"client_id": {"$in": data["clients"]}})
    db.office_cases.delete_many({"client_id": {"$in": data["clients"]}})
    db.office_crm_contatos.delete_many({"client_id": {"$in": data["clients"]}})
    db.office_crm_tarefas.delete_many({"tarefa_id": {"$in": data["tarefas"]}})
    db.office_members.delete_many({"user_id": {"$in": [mem_uid, oth_uid]}})
    db.offices.delete_one({"office_id": oth_off})
    db.users.delete_many({"user_id": {"$in": [mem_uid, oth_uid, blk_uid]}})
    db.credit_ledger.delete_many({"user_id": {"$in": [blk_uid]}})
    db.notifications.delete_many({"user_id": {"$in": [mem_uid, oth_uid, blk_uid]}})
    db.audit_log.delete_many({"patient_id": blk_uid})


class TestCrmOwner:
    def test_funil(self, ctx):
        r = requests.get(f"{API}/office/crm/funil", headers=_h(ctx["owner"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert [e["key"] for e in d["etapas"]] == ["triagem", "proposta", "contrato", "documentacao", "analise", "protocolo", "acompanhamento", "recurso", "concluido"]
        fs = {f["key"]: f for f in d["funis"]}
        assert list(fs) == ["captacao", "trabalho"]
        assert [e["key"] for e in fs["captacao"]["etapas"]] == ["triagem", "proposta", "contrato"]
        assert [e["key"] for e in fs["trabalho"]["etapas"]] == ["documentacao", "analise", "protocolo", "acompanhamento", "recurso", "concluido"]
        assert fs["captacao"]["label"] == "Captação" and fs["trabalho"]["label"] == "Trabalho"
        assert fs["captacao"]["count"] + fs["trabalho"]["count"] == len(d["clientes"])
        for f in fs.values():
            assert sum(e["count"] for e in f["etapas"]) == f["count"]
        assert all(c["funil"] in ("captacao", "trabalho") and "contratado_em" in c for c in d["clientes"])
        carlos = next(c for c in d["clientes"] if c["client_id"] == "oc_04be4bec1fb4")
        assert carlos["etapa"] == "documentacao" and carlos["funil"] == "trabalho"
        assert d["ve_tudo"] is True and isinstance(d["equipe"], list)
        assert any(c["name"] == "Carlos Teste CRM" for c in d["clientes"])
        assert sum(e["count"] for e in d["etapas"]) == len(d["clientes"])

    def test_criar_cliente_com_processo_e_detalhe(self, ctx):
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(ctx["owner"]), json={
            "name": "TEST_Cliente Dono", "whatsapp": "11999990000", "area": "Previdenciário", "processo": "TEST-0001", "honorarios": 1500, "etapa": "proposta"}, timeout=30)
        assert r.status_code == 200, r.text
        cid = r.json()["client_id"]
        ctx["clients"].append(cid)
        ctx["cid_owner"] = cid
        assert db.office_cases.find_one({"client_id": cid, "processo": "TEST-0001", "office_id": OWNER_OFFICE})
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert g["cliente"]["etapa"] == "proposta" and g["cliente"]["honorarios"] == 1500
        assert any(s["tipo"] == "Caso aberto" for s in g["servicos"])
        assert any(c["tipo"] == "sistema" for c in g["contatos"])

    def test_etapa_invalida(self, ctx):
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(ctx["owner"]), json={"name": "TEST_X", "etapa": "xx"}, timeout=30)
        assert r.status_code == 422

    def test_mover_etapa_e_contato(self, ctx):
        cid = ctx["cid_owner"]
        r = requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), json={"etapa": "contrato"}, timeout=30)
        assert r.status_code == 200
        r = requests.post(f"{API}/office/crm/clientes/{cid}/contatos", headers=_h(ctx["owner"]), json={"tipo": "ligacao", "texto": "TEST_ligou"}, timeout=30)
        assert r.status_code == 200
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert g["cliente"]["etapa"] == "contrato"
        assert any(c["texto"] == "TEST_ligou" and c["tipo_nome"] == "Ligação" for c in g["contatos"])
        assert any("Proposta → Contrato" in c["texto"] for c in g["contatos"])
        assert g["cliente"]["funil"] == "captacao" and g["cliente"]["contratado_em"] is None
        bad = requests.post(f"{API}/office/crm/clientes/{cid}/contatos", headers=_h(ctx["owner"]), json={"tipo": "zz", "texto": "x"}, timeout=30)
        assert bad.status_code == 422

    def test_iniciar_trabalho_contratado(self, ctx):
        cid = ctx["cid_owner"]
        r = requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), json={"etapa": "documentacao"}, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert g["cliente"]["etapa"] == "documentacao" and g["cliente"]["funil"] == "trabalho"
        assert g["cliente"]["contratado_em"]
        assert any(c["texto"] == "Contratado: enviado para Trabalho (Documentação)." for c in g["contatos"])
        ctx["contratado_em"] = g["cliente"]["contratado_em"]
        # mover dentro do trabalho: histórico "Etapa: A → B" e contratado_em mantido
        r = requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), json={"etapa": "analise"}, timeout=30)
        assert r.status_code == 200
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert any(c["texto"] == "Etapa: Documentação → Análise e cálculo." for c in g["contatos"])
        assert g["cliente"]["contratado_em"] == ctx["contratado_em"]
        d = requests.get(f"{API}/office/crm/funil", headers=_h(ctx["owner"]), timeout=30).json()
        c = next(x for x in d["clientes"] if x["client_id"] == cid)
        assert c["funil"] == "trabalho" and c["etapa"] == "analise"

    def test_etapa_antiga_em_curso(self, ctx):
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(ctx["owner"]), json={"name": "TEST_Antigo", "etapa": "triagem"}, timeout=30)
        cid = r.json()["client_id"]
        ctx["clients"].append(cid)
        db.office_clients.update_one({"client_id": cid}, {"$set": {"etapa": "em_curso"}})
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert g["cliente"]["etapa"] == "documentacao" and g["cliente"]["funil"] == "trabalho"
        # patch para em_curso agora é inválido
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), json={"etapa": "em_curso"}, timeout=30).status_code == 422
        # de em_curso (trabalho) para analise não grava contratado_em novo
        requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), json={"etapa": "analise"}, timeout=30)
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(ctx["owner"]), timeout=30).json()
        assert g["cliente"]["contratado_em"] is None
        assert any(c["texto"] == "Etapa: Documentação → Análise e cálculo." for c in g["contatos"])

    def test_atribuir_responsavel_membro(self, ctx):
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(ctx["owner"]), json={"name": "TEST_Cliente do Membro", "responsavel": ctx["mem_uid"]}, timeout=30)
        assert r.status_code == 200, r.text
        ctx["cid_mem"] = r.json()["client_id"]
        ctx["clients"].append(ctx["cid_mem"])
        bad = requests.post(f"{API}/office/crm/clientes", headers=_h(ctx["owner"]), json={"name": "TEST_Y", "responsavel": "user_nao_existe"}, timeout=30)
        assert bad.status_code == 422

    def test_tarefas_crud(self, ctx):
        prazo = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["owner"]), json={
            "titulo": "TEST_Protocolar", "categoria": "peticao", "client_id": ctx["cid_owner"], "prazo": prazo}, timeout=30)
        assert r.status_code == 200, r.text
        tid = r.json()["tarefa_id"]
        ctx["tarefas"].append(tid)
        ctx["tid_owner"] = tid
        lst = requests.get(f"{API}/office/crm/tarefas", headers=_h(ctx["owner"]), timeout=30).json()
        t = next(x for x in lst["tarefas"] if x["tarefa_id"] == tid)
        assert t["cliente_nome"] == "TEST_Cliente Dono" and t["feito"] is False
        assert requests.patch(f"{API}/office/crm/tarefas/{tid}", headers=_h(ctx["owner"]), json={"feito": True}, timeout=30).status_code == 200
        assert db.office_crm_tarefas.find_one({"tarefa_id": tid})["feito"] is True
        assert requests.patch(f"{API}/office/crm/tarefas/{tid}", headers=_h(ctx["owner"]), json={"feito": False}, timeout=30).status_code == 200

    def test_tarefa_categoria_invalida(self, ctx):
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["owner"]), json={"titulo": "TEST_c", "categoria": "zz", "prazo": datetime.now(timezone.utc).isoformat()}, timeout=30)
        assert r.status_code == 422

    def test_lembrete_uma_vez(self, ctx):
        import asyncio
        import server
        asyncio.run(server._crm_lembretes_uma_vez())
        t = db.office_crm_tarefas.find_one({"tarefa_id": ctx["tid_owner"]})
        assert t["avisado_em"] is not None


class TestCrmVisibilidade:
    def test_membro_ve_so_os_seus(self, ctx):
        r = requests.get(f"{API}/office/crm/funil", headers=_h(ctx["mem"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        ids = {c["client_id"] for c in d["clientes"]}
        assert d["ve_tudo"] is False
        assert ctx["cid_mem"] in ids and ctx["cid_owner"] not in ids and "oc_04be4bec1fb4" not in ids

    def test_membro_404_cliente_alheio(self, ctx):
        assert requests.get(f"{API}/office/crm/clientes/{ctx['cid_owner']}", headers=_h(ctx["mem"]), timeout=30).status_code == 404
        assert requests.patch(f"{API}/office/crm/clientes/{ctx['cid_owner']}", headers=_h(ctx["mem"]), json={"etapa": "documentacao"}, timeout=30).status_code == 404

    def test_membro_responsavel_403(self, ctx):
        r = requests.patch(f"{API}/office/crm/clientes/{ctx['cid_mem']}", headers=_h(ctx["mem"]), json={"responsavel": ctx["mem_uid"]}, timeout=30)
        assert r.status_code == 403 and r.json().get("detail") == "so_proprietario"
        ok = requests.patch(f"{API}/office/crm/clientes/{ctx['cid_mem']}", headers=_h(ctx["mem"]), json={"etapa": "documentacao"}, timeout=30)
        assert ok.status_code == 200

    def test_membro_tarefas(self, ctx):
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["mem"]), json={"titulo": "TEST_Tarefa membro", "prazo": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}, timeout=30)
        assert r.status_code == 200, r.text
        ctx["tarefas"].append(r.json()["tarefa_id"])
        lst = requests.get(f"{API}/office/crm/tarefas", headers=_h(ctx["mem"]), timeout=30).json()
        ids = {t["tarefa_id"] for t in lst["tarefas"]}
        assert r.json()["tarefa_id"] in ids and ctx["tid_owner"] not in ids
        assert requests.patch(f"{API}/office/crm/tarefas/{ctx['tid_owner']}", headers=_h(ctx["mem"]), json={"feito": True}, timeout=30).status_code == 404
        # tarefa em cliente alheio
        bad = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["mem"]), json={"titulo": "TEST_z", "client_id": ctx["cid_owner"], "prazo": datetime.now(timezone.utc).isoformat()}, timeout=30)
        assert bad.status_code == 404

    def test_detalhe_membro_so_proprias_tarefas(self, ctx):
        # dono cria tarefa própria no cliente do membro; membro não deve vê-la no detalhe
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["owner"]), json={"titulo": "TEST_Tarefa do dono", "client_id": ctx["cid_mem"],
                          "prazo": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}, timeout=30)
        assert r.status_code == 200, r.text
        tdono = r.json()["tarefa_id"]
        ctx["tarefas"].append(tdono)
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(ctx["mem"]), json={"titulo": "TEST_Tarefa minha", "client_id": ctx["cid_mem"],
                          "prazo": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}, timeout=30)
        tmem = r.json()["tarefa_id"]
        ctx["tarefas"].append(tmem)
        g = requests.get(f"{API}/office/crm/clientes/{ctx['cid_mem']}", headers=_h(ctx["mem"]), timeout=30).json()
        ids = {t["tarefa_id"] for t in g["tarefas"]}
        assert tmem in ids and tdono not in ids
        go = requests.get(f"{API}/office/crm/clientes/{ctx['cid_mem']}", headers=_h(ctx["owner"]), timeout=30).json()
        assert {tmem, tdono} <= {t["tarefa_id"] for t in go["tarefas"]}

    def test_isolamento_escritorios(self, ctx):
        d = requests.get(f"{API}/office/crm/funil", headers=_h(ctx["oth"]), timeout=30).json()
        assert d["clientes"] == []
        assert requests.get(f"{API}/office/crm/clientes/{ctx['cid_owner']}", headers=_h(ctx["oth"]), timeout=30).status_code == 404
        assert requests.delete(f"{API}/office/crm/tarefas/{ctx['tid_owner']}", headers=_h(ctx["oth"]), timeout=30).status_code == 404

    def test_delete_logico(self, ctx):
        tid = ctx["tid_owner"]
        assert requests.delete(f"{API}/office/crm/tarefas/{tid}", headers=_h(ctx["owner"]), timeout=30).status_code == 200
        assert db.office_crm_tarefas.find_one({"tarefa_id": tid})["apagada_em"] is not None
        lst = requests.get(f"{API}/office/crm/tarefas", headers=_h(ctx["owner"]), timeout=30).json()
        assert tid not in {t["tarefa_id"] for t in lst["tarefas"]}
        assert requests.delete(f"{API}/office/crm/tarefas/{tid}", headers=_h(ctx["owner"]), timeout=30).status_code == 404


class TestAdminCrm:
    def test_listar_filtros(self, ctx):
        for f in ("todos", "assinantes", "loja", "bloqueados"):
            r = requests.get(f"{API}/admin/crm/usuarios", headers=_h(ctx["admin"]), params={"filtro": f}, timeout=30)
            assert r.status_code == 200, (f, r.text)
            assert isinstance(r.json(), list)
        r = requests.get(f"{API}/admin/crm/usuarios", headers=_h(ctx["admin"]), params={"q": "TEST_Bloq"}, timeout=30)
        assert any(u["user_id"] == ctx["blk_uid"] for u in r.json())
        assert requests.get(f"{API}/admin/crm/usuarios", headers=_h(ctx["owner"]), timeout=30).status_code in (401, 403)

    def test_detalhe_e_creditos(self, ctx):
        uid = ctx["blk_uid"]
        d = requests.get(f"{API}/admin/crm/usuarios/{uid}", headers=_h(ctx["admin"]), timeout=30)
        assert d.status_code == 200 and d.json()["ai_credits"] == 2
        r = requests.post(f"{API}/admin/crm/usuarios/{uid}/creditos", headers=_h(ctx["admin"]), json={"delta": 3, "motivo": "TEST_bonus"}, timeout=30)
        assert r.status_code == 200 and r.json()["ai_credits"] == 5
        r = requests.post(f"{API}/admin/crm/usuarios/{uid}/creditos", headers=_h(ctx["admin"]), json={"delta": -10, "motivo": "TEST_tirar"}, timeout=30)
        assert r.status_code == 409
        assert db.users.find_one({"user_id": uid})["ai_credits"] == 5
        d = requests.get(f"{API}/admin/crm/usuarios/{uid}", headers=_h(ctx["admin"]), timeout=30).json()
        assert any(m.get("motivo") == "TEST_bonus" for m in d["movimentos"])
        assert requests.get(f"{API}/admin/crm/usuarios/nao_existe", headers=_h(ctx["admin"]), timeout=30).status_code == 404
        r = requests.post(f"{API}/admin/crm/usuarios/user_TEST_nao_existe/creditos", headers=_h(ctx["admin"]), json={"delta": 3, "motivo": "TEST_x"}, timeout=30)
        assert r.status_code == 404, r.text
        r = requests.post(f"{API}/admin/crm/usuarios/user_TEST_nao_existe/creditos", headers=_h(ctx["admin"]), json={"delta": -3, "motivo": "TEST_x"}, timeout=30)
        assert r.status_code == 404, r.text

    def test_bloqueio_e_reativar(self, ctx):
        uid = ctx["blk_uid"]
        assert requests.get(f"{API}/auth/me", headers=_h(ctx["blk"]), timeout=30).status_code == 200
        r = requests.post(f"{API}/admin/crm/usuarios/{uid}/bloqueio", headers=_h(ctx["admin"]), json={"bloquear": True, "motivo": "TEST_fraude"}, timeout=30)
        assert r.status_code == 200 and r.json()["bloqueado"] is True
        me = requests.get(f"{API}/auth/me", headers=_h(ctx["blk"]), timeout=30)
        assert me.status_code == 403 and me.json().get("detail") == "conta_bloqueada"
        lst = requests.get(f"{API}/admin/crm/usuarios", headers=_h(ctx["admin"]), params={"filtro": "bloqueados"}, timeout=30).json()
        assert any(u["user_id"] == uid for u in lst)
        r = requests.post(f"{API}/admin/crm/usuarios/{uid}/bloqueio", headers=_h(ctx["admin"]), json={"bloquear": False}, timeout=30)
        assert r.status_code == 200
        assert requests.get(f"{API}/auth/me", headers=_h(ctx["blk"]), timeout=30).status_code == 200

    def test_nao_bloqueia_admin(self, ctx):
        adm = db.users.find_one({"email": "equipe@inssfacil.com"}, {"user_id": 1})
        r = requests.post(f"{API}/admin/crm/usuarios/{adm['user_id']}/bloqueio", headers=_h(ctx["admin"]), json={"bloquear": True, "motivo": "x"}, timeout=30)
        assert r.status_code == 403

    def test_suporte_etapa(self, ctx):
        p = db.support_pedidos.find_one({}, {"_id": 0, "pedido_id": 1, "status": 1, "responsavel_id": 1, "responsavel_nome": 1})
        if not p:
            pytest.skip("sem pedido de suporte")
        r = requests.post(f"{API}/admin/suporte/pedidos/{p['pedido_id']}/etapa", headers=_h(ctx["admin"]), json={"status": "em_atendimento"}, timeout=30)
        try:
            assert r.status_code == 200, r.text
            assert r.json().get("responsavel_nome")
            lst = requests.get(f"{API}/admin/suporte/pedidos", headers=_h(ctx["admin"]), params={"status": "em_atendimento"}, timeout=30)
            assert lst.status_code == 200
            body = lst.json()
            items = body if isinstance(body, list) else (body.get("pedidos") or body.get("items") or [])
            assert any(x.get("pedido_id") == p["pedido_id"] for x in items)
            assert all(x.get("status") == "em_atendimento" for x in items)
            assert requests.post(f"{API}/admin/suporte/pedidos/{p['pedido_id']}/etapa", headers=_h(ctx["admin"]), json={"status": "xx"}, timeout=30).status_code == 422
        finally:  # restaura o pedido
            db.support_pedidos.update_one({"pedido_id": p["pedido_id"]}, {"$set": {k: p.get(k) for k in ("status", "responsavel_id", "responsavel_nome")}})


def _cpf():
    import random
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            s_ = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
            n.append((s_ * 10 % 11) % 10)
        c = "".join(map(str, n))
        if not db.users.find_one({"cpf": {"$in": [c, f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"]}}):
            return c


class TestBloqueioLogin:
    """Usuário bloqueado recebe 403 conta_bloqueada nas 3 formas de login; reativado entra normalmente."""

    @pytest.fixture(scope="class")
    def blk(self):
        import bcrypt
        uid = f"user_TEST_bl{uuid.uuid4().hex[:6]}"
        email, cpf = f"{uid.lower()}@exemplo.com", _cpf()
        db.users.insert_one({"user_id": uid, "email": email, "name": "TEST_BlkLogin", "role": "patient", "cpf": cpf, "created_at": datetime.now(timezone.utc),
                             "password_hash": bcrypt.hashpw(b"TEST_senha123", bcrypt.gensalt()).decode(),
                             "pin_hash": bcrypt.hashpw(b"4821", bcrypt.gensalt()).decode(), "bloqueado": True, "bloqueado_motivo": "TEST"})
        yield {"uid": uid, "email": email, "cpf": cpf}
        db.users.delete_one({"user_id": uid})
        db.user_sessions.delete_many({"user_id": uid})

    def test_login_email_bloqueado(self, blk):
        r = requests.post(f"{API}/auth/login", json={"email": blk["email"], "password": "TEST_senha123"}, timeout=30)
        assert r.status_code == 403 and r.json().get("detail") == "conta_bloqueada", r.text

    def test_pin_bloqueado(self, blk):
        r = requests.post(f"{API}/auth/pin/entrar", json={"cpf": blk["cpf"], "pin": "4821"}, timeout=30)
        assert r.status_code == 403 and r.json().get("detail") == "conta_bloqueada", r.text

    def test_senha_cpf_bloqueado(self, blk):
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": blk["cpf"], "senha": "TEST_senha123"}, timeout=30)
        assert r.status_code == 403 and r.json().get("detail") == "conta_bloqueada", r.text

    def test_senha_errada_bloqueado_nao_revela(self, blk):
        r = requests.post(f"{API}/auth/login", json={"email": blk["email"], "password": "errada"}, timeout=30)
        assert r.status_code == 401

    def test_reativado_entra(self, blk):
        db.users.update_one({"user_id": blk["uid"]}, {"$set": {"bloqueado": False}})
        r = requests.post(f"{API}/auth/login", json={"email": blk["email"], "password": "TEST_senha123"}, timeout=30)
        assert r.status_code == 200 and r.json().get("session_token")
        r = requests.post(f"{API}/auth/pin/entrar", json={"cpf": blk["cpf"], "pin": "4821"}, timeout=30)
        assert r.status_code == 200, r.text


class TestLembreteRetry:
    """Falha de e-mail: incrementa email_falhas e marca avisado_app sem fechar; na 5a falha fecha (avisado_em)."""

    def test_retry_ate_5(self, ctx, monkeypatch):
        import asyncio
        import server
        tid = f"tf_TEST{uuid.uuid4().hex[:8]}"
        db.office_crm_tarefas.insert_one({"tarefa_id": tid, "office_id": OWNER_OFFICE, "titulo": "TEST_retry", "categoria": "outro", "client_id": None,
                                          "processo": "", "responsavel": ctx["mem_uid"], "prazo": datetime.now(timezone.utc) - timedelta(minutes=1),
                                          "lembrete_email": True, "feito": False, "avisado_em": None, "apagada_em": None, "created_at": datetime.now(timezone.utc)})
        ctx["tarefas"].append(tid)
        calls = {"n": 0}

        async def falha(**k):
            calls["n"] += 1
            raise RuntimeError("smtp down")
        monkeypatch.setattr(server, "send_email", falha)

        async def roda(n):
            # motor client is bound to loop; recreate per run
            from motor.motor_asyncio import AsyncIOMotorClient
            server.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            for _ in range(n):
                await server._crm_lembretes_uma_vez()
        asyncio.run(roda(1))
        t = db.office_crm_tarefas.find_one({"tarefa_id": tid})
        assert t["email_falhas"] == 1 and t["avisado_app"] is True and t["avisado_em"] is None
        notifs1 = db.notifications.count_documents({"user_id": ctx["mem_uid"], "title": "Prazo do escritório"})
        asyncio.run(roda(4))
        t = db.office_crm_tarefas.find_one({"tarefa_id": tid})
        assert t["avisado_em"] is not None and t["email_falhas"] == 4
        assert db.notifications.count_documents({"user_id": ctx["mem_uid"], "title": "Prazo do escritório"}) == notifs1
        assert calls["n"] >= 5
