# iter426: perfis autônomos — entrada por perfil; troca manual grava perfil_inicial; motor grátis 1x POR PERFIL (mg:{uid}:{kind})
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
RT_OK = {"situacao_receita": "normal", "linhas": [{"competencia": "01/2024", "tipo": "empregado", "vinculo": "TEST A", "remuneracao": "8000,00", "descontado": "900,00", "aliquota": ""},
                                                {"competencia": "01/2024", "tipo": "empregado", "vinculo": "TEST B", "remuneracao": "6000,00", "descontado": "700,00", "aliquota": ""}]}
S = {"users": [], "offices": []}


def _code(r):
    try:
        d = r.json().get("detail")
    except Exception:
        return None
    return d.get("codigo") if isinstance(d, dict) else d


def _user(perfil):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i426{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i426", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def E():
    uid, h = _user("escritorio")
    r = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i426 Juridico", "kind": "escritorio"}, timeout=30)
    assert r.status_code in (200, 201), r.text
    esc = r.json()["office_id"]; S["offices"].append(esc)  # sem assinatura: motor grátis 1x
    yield {"uid": uid, "h": h, "esc": esc}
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


class TestMotorGratisPorPerfil:
    def test_juridico_gratis_1x(self, E):
        h = {**E["h"], "X-Office-Id": E["esc"]}
        r1 = requests.post(f"{API}/office/motores/restituicao-teto", headers=h, json={"dados": RT_OK}, timeout=30)
        assert r1.status_code == 200, r1.text[:300]
        assert r1.json()["consumo"]["status"] == "gratis_unico"
        r2 = requests.post(f"{API}/office/motores/restituicao-teto", headers=h, json={"dados": RT_OK}, timeout=30)
        assert r2.status_code == 402 and _code(r2) == "MO-09", r2.text[:300]

    def test_cria_contabil_ativo_muda_perfil(self, E):
        r = requests.post(f"{API}/offices", headers=E["h"], json={"name": "TEST_i426 · Contador", "kind": "contabil"}, timeout=30)
        assert r.status_code in (200, 201), r.text
        E["cont"] = r.json()["office_id"]; S["offices"].append(E["cont"])
        a = requests.post(f"{API}/espacos/ativo", headers=E["h"], json={"office_id": E["cont"]}, timeout=30)
        assert a.status_code == 200 and a.json()["office_id"] == E["cont"]
        assert DB.users.find_one({"user_id": E["uid"]})["perfil_inicial"] == "contabil"
        assert requests.get(f"{API}/office/members", headers=E["h"], timeout=30).json()["office"]["kind"] == "contabil"

    def test_contador_gratis_de_novo(self, E):
        h = {**E["h"], "X-Office-Id": E["cont"]}
        r1 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=h, json={"dados": ENV_OK}, timeout=30)
        assert r1.status_code == 200, r1.text[:300]
        assert r1.json()["consumo"]["status"] == "gratis_unico"
        r2 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=h, json={"dados": ENV_OK}, timeout=30)
        assert r2.status_code == 402 and _code(r2) == "MO-09", r2.text[:300]

    def test_chaves_por_perfil(self, E):
        ids = sorted(d["_id"] for d in DB.motor_gratis.find({"user_id": E["uid"]}, {"_id": 1}))
        assert ids == [f"mg:{E['uid']}:contabil", f"mg:{E['uid']}:escritorio"]

    def test_volta_juridico_muda_perfil(self, E):
        a = requests.post(f"{API}/espacos/ativo", headers=E["h"], json={"office_id": E["esc"]}, timeout=30)
        assert a.status_code == 200
        assert DB.users.find_one({"user_id": E["uid"]})["perfil_inicial"] == "escritorio"
        assert len(requests.get(f"{API}/offices/mine", headers=E["h"], timeout=30).json()) == 2

    def test_ativo_de_outro_espaco_403(self, E):
        uid2, h2 = _user("escritorio")
        a = requests.post(f"{API}/espacos/ativo", headers=h2, json={"office_id": E["esc"]}, timeout=30)
        assert a.status_code == 403
        assert DB.users.find_one({"user_id": uid2})["perfil_inicial"] == "escritorio"

    def test_sem_token_401(self, E):
        assert requests.post(f"{API}/espacos/ativo", json={"office_id": E["esc"]}, timeout=30).status_code == 401
