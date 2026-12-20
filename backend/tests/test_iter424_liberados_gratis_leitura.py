# iter424: leitura IA só com assinatura (MO-08), motor grátis 1 vez (MO-09), serviços/módulos liberados por perfil
import os, uuid, base64
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
S = {"users": [], "offices": []}
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
BPC_OK = {"tipo": "idoso", "nascimento": "01/01/1955", "pessoas": "3", "renda_familia": "600", "cadunico": "sim"}
ENV_OK = {"linhas": [{"nome": "TEST X", "nascimento": "10/05/1964", "sexo": "m", "anos_especial": "0"}]}


def mk_user(tag, perfil="consumidor"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i424{tag}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i424 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}, tok


def mk_office(h, kind, status):
    r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i424 {kind}", "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    S["offices"].append(oid)
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": status, "TEST_i424": True}}, upsert=True)
    return oid


@pytest.fixture(scope="module")
def E():
    cu, ch, _ = mk_user("cons")
    ou, oh, otok = mk_user("emp_in", "empresa")
    oid_in = mk_office(oh, "empresa", "inativa")
    au, ah, atok = mk_user("emp_at", "empresa")
    oid_at = mk_office(ah, "empresa", "ativa")
    ku, kh, ktok = mk_user("cont", "contabil")
    oid_k = mk_office(kh, "contabil", "ativa")
    adm = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    at = adm.json().get("session_token") if adm.status_code == 200 else None
    import json
    json.dump({"emp_in": [otok, oid_in], "emp_at": [atok, oid_at], "cont": [ktok, oid_k], "S": S}, open("/tmp/iter424.json", "w"))
    yield {"ch": ch, "cu": cu, "oh_in": {**oh, "X-Office-Id": oid_in}, "ou": ou, "ah": {**ah, "X-Office-Id": oid_at}, "au": au, "kh": {**kh, "X-Office-Id": oid_k},
           "adm": {"Authorization": f"Bearer {at}", "Content-Type": "application/json"} if at else None}
    if os.environ.get("KEEP_I424"):
        json.dump({"emp_in": [otok, oid_in], "emp_at": [atok, oid_at], "cont": [ktok, oid_k], "S": S}, open("/tmp/iter424.json", "w"))
        return
    limpar()


def limpar():
    DB.motor_gratis.delete_many({"user_id": {"$in": S["users"]}})  # iter426: chaves mg:{uid}:{kind}
    for o in S["offices"]:
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "teste_gratis"):
            DB[col].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o})
        DB.offices.delete_one({"office_id": o})
    for col in ("motor_resultados", "consultas", "assento_presenca", "acesso_espaco_log", "notifications", "acomp_avisos"):
        DB[col].delete_many({"user_id": {"$in": S["users"]}})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


def _code(r):
    d = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else None
    return d.get("codigo") if isinstance(d, dict) else d


class TestLeituraIA:
    def test_profile_extract_sem_assinatura_402(self, E):
        r = requests.post(f"{API}/profile/extract", headers=E["ch"], json={"doc_ids": ["doc_TEST_nao_existe"]}, timeout=30)
        assert r.status_code == 402, r.text
        assert _code(r) == "MO-08" and r.json()["detail"]["planos"] is True

    def test_office_motor_ler_inativa_402(self, E):
        h = {k: v for k, v in E["oh_in"].items() if k != "Content-Type"}
        r = requests.post(f"{API}/office/motores/mapa-envelhecimento/ler", headers=h, files={"f": ("a.png", PNG, "image/png")}, timeout=60)
        assert r.status_code == 402, r.text
        assert _code(r) == "MO-08"

    def test_office_leitura_ia_inativa_402(self, E):
        h = {k: v for k, v in E["oh_in"].items() if k != "Content-Type"}
        r = requests.post(f"{API}/office/leitura/ia", headers=h, files={"file": ("a.png", PNG, "image/png")}, data={"documento": "CNIS"}, timeout=60)
        assert r.status_code == 402, r.text
        assert _code(r) == "MO-08"

    def test_office_leitura_ia_ativa_prossegue(self, E):
        h = {k: v for k, v in E["ah"].items() if k != "Content-Type"}
        r = requests.post(f"{API}/office/leitura/ia", headers=h, files={"file": ("a.png", PNG, "image/png")}, data={"documento": "CNIS"}, timeout=120)
        assert r.status_code != 402, r.text
        print("leitura/ia ativa:", r.status_code, r.text[:200])


class TestMotorGratis:
    def test_consumidor_422_nao_consome_depois_gratis_depois_402(self, E):
        r0 = requests.post(f"{API}/motores/bpc-loas", headers=E["ch"], json={"dados": {"tipo": "xx", "nascimento": "abc"}}, timeout=30)
        assert r0.status_code == 422, r0.text
        assert DB.motor_gratis.find_one({"_id": f"mg:{E['cu']}:consumidor"}) is None
        r1 = requests.post(f"{API}/motores/bpc-loas", headers=E["ch"], json={"dados": BPC_OK}, timeout=30)
        assert r1.status_code == 200, r1.text
        assert r1.json().get("gratis_unico") is True
        r2 = requests.post(f"{API}/motores/bpc-loas", headers=E["ch"], json={"dados": BPC_OK}, timeout=30)
        assert r2.status_code == 402, r2.text
        assert _code(r2) == "MO-09"

    def test_office_sem_credito_gratis_unico_depois_402(self, E):
        r1 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=E["oh_in"], json={"dados": ENV_OK}, timeout=30)
        assert r1.status_code == 200, r1.text
        assert r1.json()["consumo"]["status"] == "gratis_unico"
        r2 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=E["oh_in"], json={"dados": ENV_OK}, timeout=30)
        assert r2.status_code == 402, r2.text
        print("office 2nd:", r2.text[:200])

    def test_office_ativa_cobra_normal(self, E):
        r = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=E["ah"], json={"dados": ENV_OK}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["consumo"]["status"] != "gratis_unico" and not r.json().get("gratis_unico")


class TestLiberados:
    def test_espaco_liberados_contabil(self, E):
        r = requests.get(f"{API}/espaco/liberados", headers=E["kh"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["kind"] == "contabil" and isinstance(d["catalogo"], list) and isinstance(d["liberados"], list)
        assert "djen" in d["modulos_desligados"], d["modulos_desligados"]
        assert "peca-judicial-previdenciaria" not in d["liberados"]
        assert set(d["liberados"]) <= set(d["catalogo"])

    def test_espaco_liberados_empresa(self, E):
        d = requests.get(f"{API}/espaco/liberados", headers=E["ah"], timeout=30).json()
        assert d["kind"] == "empresa" and "peca-judicial-previdenciaria" not in d["liberados"]

    def test_catalogo_empresa_sem_peca(self):
        r = requests.get(f"{API}/catalogo", params={"perfil": "empresa"}, timeout=30)
        assert r.status_code == 200
        slugs = [i["slug"] for i in r.json()["itens"]]
        assert "peca-judicial-previdenciaria" not in slugs and len(slugs) > 0

    def test_catalogo_contabil_sem_peca(self):
        slugs = [i["slug"] for i in requests.get(f"{API}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["itens"]]
        assert "peca-judicial-previdenciaria" not in slugs

    def test_espaco_servicos_empresa_sem_tr09(self, E):
        r = requests.get(f"{API}/espaco/servicos", headers=E["ah"], timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        itens = body if isinstance(body, list) else [x for k in body.values() if isinstance(k, list) for x in k if isinstance(x, dict)]
        lib = set(requests.get(f"{API}/espaco/liberados", headers=E["ah"], timeout=30).json()["liberados"])
        cat = set(requests.get(f"{API}/espaco/liberados", headers=E["ah"], timeout=30).json()["catalogo"])
        assert not [x for x in itens if x.get("codigo") == "TR-09"]
        assert not [x["slug"] for x in itens if x.get("slug") == "peca-judicial-previdenciaria"]
        desl = [x["slug"] for x in itens if x.get("slug") in cat and x["slug"] not in lib]
        assert not desl, f"serviços desligados aparecendo: {desl}"


class TestConsumidorAssinante:
    def test_extract_e_motor_com_plano_pf(self, E):
        uid, h, _ = mk_user("pf")
        pid = f"TEST_i424_ped_{uuid.uuid4().hex[:6]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "ilimitado-consumidor", "status": "pago", "pago_ate": datetime.now(timezone.utc) + timedelta(days=20), "TEST_i424": True})
        try:
            r = requests.post(f"{API}/profile/extract", headers=h, json={"doc_ids": ["doc_TEST_nao_existe"]}, timeout=30)
            assert r.status_code == 200, r.text
            r2 = requests.post(f"{API}/motores/bpc-loas", headers=h, json={"dados": BPC_OK}, timeout=30)
            print("motor PF:", r2.status_code, r2.text[:160])
            assert r2.status_code in (200, 402) and not (r2.status_code == 200 and r2.json().get("gratis_unico"))
        finally:
            DB.servico_pedidos.delete_one({"pedido_id": pid})
            DB.ilim_pf_usos.delete_many({"user_id": uid})
            DB.motor_gratis.delete_many({"user_id": uid})


if __name__ == "__main__":  # python test_iter424_liberados_gratis_leitura.py clean  (limpa os ids guardados em /tmp/iter424.json)
    import json, sys
    if sys.argv[1:] == ["clean"]:
        S.update(json.load(open("/tmp/iter424.json"))["S"])
        limpar()
        print("limpo", S)
