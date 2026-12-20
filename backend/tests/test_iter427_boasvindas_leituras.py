# iter427: Boas-vindas do Perfil (GET /api/espaco/boas-vindas) e Saldo de Leituras (GET /api/espaco/leituras, /api/me/leituras)
import os, uuid
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
ENV_OK = {"linhas": [{"nome": "TEST X", "nascimento": "10/05/1964", "sexo": "m", "anos_especial": "0"}]}
S = {"users": [], "offices": []}


def _user(perfil="escritorio"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i427{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i427", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _office(h, name, kind):
    r = requests.post(f"{API}/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]; S["offices"].append(oid)
    return oid


def _ativo(h, oid):
    a = requests.post(f"{API}/espacos/ativo", headers=h, json={"office_id": oid}, timeout=30)
    assert a.status_code == 200 and a.json()["office_id"] == oid, a.text[:300]


def _sub(oid, plano):
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "plano": plano, "TEST_i427": True}}, upsert=True)


@pytest.fixture(scope="module")
def E():
    uid, h = _user()
    esc = _office(h, "TEST_i427 Juridico", "escritorio"); _sub(esc, "ilim_escritorio")  # 1º perfil, com assinatura
    cont = _office(h, "TEST_i427 · Contador", "contabil")  # 2º perfil, sem assinatura
    yield {"uid": uid, "h": h, "esc": esc, "cont": cont}
    for u in S["users"]:
        DB.motor_gratis.delete_many({"user_id": u})
        for col in ("motor_resultados", "consultas", "motor_consultas", "assento_presenca", "acesso_espaco_log", "notifications", "acomp_avisos", "user_sessions", "motor_autos"):
            DB[col].delete_many({"user_id": u})
    for o in S["offices"]:
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "teste_gratis"):
            DB[col].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


class TestBoasVindas:
    def test_sem_token_401(self):
        assert requests.get(f"{API}/espaco/boas-vindas", timeout=30).status_code == 401

    def test_contador_2o_perfil(self, E):
        _ativo(E["h"], E["cont"])
        d = requests.get(f"{API}/espaco/boas-vindas", headers=E["h"], timeout=30).json()
        assert d["perfil"] == "contabil" and d["nome"] == "Aposentei! Contador"
        assert d["assinatura"] is False and d["gratis_motor"] is True
        assert d["desconto_pct"] == 10
        assert isinstance(d["servicos"], int) and d["servicos"] > 0
        assert isinstance(d["modulos"], list)
        assert d["a_partir_de"] is None or float(d["a_partir_de"]) > 0
        E["bv"] = d

    def test_gratis_motor_false_apos_uso(self, E):
        _ativo(E["h"], E["cont"])
        r = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=E["h"], json={"dados": ENV_OK}, timeout=30)
        assert r.status_code == 200 and r.json()["consumo"]["status"] == "gratis_unico", r.text[:300]
        d = requests.get(f"{API}/espaco/boas-vindas", headers=E["h"], timeout=30).json()
        assert d["gratis_motor"] is False

    def test_juridico_assinado_1o_perfil(self, E):
        _ativo(E["h"], E["esc"])
        d = requests.get(f"{API}/espaco/boas-vindas", headers=E["h"], timeout=30).json()
        assert d["nome"] == "Aposentei! Jurídico" and d["assinatura"] is True and d["desconto_pct"] == 0
        assert d["gratis_motor"] is True  # o grátis do Contador não gasta o do Jurídico

    def test_empresa_3o_perfil_20(self, E):
        emp = _office(E["h"], "TEST_i427 · Empresa", "empresa")
        _sub(E["cont"], "ilim_contador")
        try:
            _ativo(E["h"], emp)
            d = requests.get(f"{API}/espaco/boas-vindas", headers=E["h"], timeout=30).json()
            assert d["nome"] == "Aposentei! Empresa" and d["desconto_pct"] == 20, d
        finally:
            DB.subscriptions.delete_many({"office_id": E["cont"]})
        d2 = requests.get(f"{API}/espaco/boas-vindas", headers=E["h"], timeout=30).json()
        assert d2["desconto_pct"] == 10  # sem a do Contador, volta a ser 2º perfil


class TestLeituras:
    def test_sem_token_401(self):
        assert requests.get(f"{API}/espaco/leituras", timeout=30).status_code == 401
        assert requests.get(f"{API}/me/leituras", timeout=30).status_code == 401

    def test_sem_assinatura(self, E):
        _ativo(E["h"], E["cont"])
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["assinatura"] is False and d["creditos_restantes"] is None
        assert d["por_credito"] >= 1

    def test_assinante_zero(self, E):
        _ativo(E["h"], E["esc"])
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["assinatura"] is True and d["feitas_mes"] == 0 and d["restam_no_credito"] == 0
        assert d["por_credito"] == 20, d
        assert d["creditos_limite"] == 8 and d["creditos_restantes"] == 8
        E["lpc"] = d["por_credito"]

    def test_assinante_3_leituras(self, E):
        _ativo(E["h"], E["esc"])
        now = datetime.now(timezone.utc)
        DB.consumos.insert_many([{"office_id": E["esc"], "key": f"leitura:TEST_i427_{i}", "servico": "leitura:TEST", "creditos": 0, "status": "ilimitado",
                                  "custo_normal": 1 if i == 0 else 0, "at": now} for i in range(3)])
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        n = E.get("lpc", 20)
        assert d["feitas_mes"] == 3 and d["restam_no_credito"] == (n - 3 % n) % n
        assert d["creditos_usados"] == 1 and d["creditos_restantes"] == 7

    def test_assinante_credito_cheio(self, E):
        _ativo(E["h"], E["esc"])
        n = E.get("lpc", 20)
        now = datetime.now(timezone.utc)
        DB.consumos.insert_many([{"office_id": E["esc"], "key": f"leitura:TEST_i427_b{i}", "servico": "leitura:TEST", "creditos": 0, "status": "ilimitado",
                                  "custo_normal": 0, "at": now} for i in range(n - 3)])
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["feitas_mes"] == n and d["restam_no_credito"] == 0

    def test_me_leituras_assinante_pelo_espaco(self, E):
        d = requests.get(f"{API}/me/leituras", headers=E["h"], timeout=30).json()
        for k in ("assinatura", "por_credito", "feitas_mes", "restam_no_credito", "creditos_restantes"):
            assert k in d
        assert d["assinatura"] is True and d["feitas_mes"] == 0 and d["restam_no_credito"] == 0

    def test_me_leituras_nao_assinante(self):
        _, h = _user("consumidor")
        d = requests.get(f"{API}/me/leituras", headers=h, timeout=30).json()
        assert d["assinatura"] is False and d["creditos_restantes"] is None and d["feitas_mes"] == 0
