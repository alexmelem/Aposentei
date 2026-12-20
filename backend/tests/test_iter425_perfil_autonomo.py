# iter425: perfis autônomos — conta Jurídico que entra no Contador ganha espaço contábil próprio (sem assinatura: MO-08 na leitura IA, motor grátis 1x)
import os, uuid, base64
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
ENV_OK = {"linhas": [{"nome": "TEST X", "nascimento": "10/05/1964", "sexo": "m", "anos_especial": "0"}]}
S = {"users": [], "offices": []}


def _code(r):
    try:
        d = r.json().get("detail")
    except Exception:
        return None
    return d.get("codigo") if isinstance(d, dict) else d


@pytest.fixture(scope="module")
def E():
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i425b{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i425b", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    r = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i425b Juridico", "kind": "escritorio"}, timeout=30)
    esc = r.json()["office_id"]; S["offices"].append(esc)
    DB.subscriptions.update_one({"office_id": esc}, {"$set": {"ilimitado": True, "status": "ativa", "TEST_i425": True}}, upsert=True)
    yield {"uid": uid, "h": h, "esc": esc}
    DB.motor_gratis.delete_many({"user_id": uid})  # iter426: chaves mg:{uid}:{kind}
    for o in S["offices"]:
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "teste_gratis"):
            DB[col].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o})
        DB.offices.delete_one({"office_id": o})
    for col in ("motor_resultados", "consultas", "assento_presenca", "acesso_espaco_log", "notifications", "acomp_avisos"):
        DB[col].delete_many({"user_id": uid})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


class TestPerfilAutonomo:
    def test_perfil_contabil_sem_espaco_nao_muda_ativo(self, E):
        r = requests.post(f"{API}/me/perfil-inicial", headers=E["h"], json={"perfil": "contabil"}, timeout=30)
        assert r.status_code == 200 and r.json()["espaco"] is None
        m = requests.get(f"{API}/office/members", headers=E["h"], timeout=30).json()
        assert m["office"]["kind"] == "escritorio"  # sem espaço contábil, o ativo continua o Jurídico (a criação é do front)

    def test_cria_contabil_e_ativa(self, E):
        r = requests.post(f"{API}/offices", headers=E["h"], json={"name": "TEST_i425b Contador", "kind": "contabil"}, timeout=30)
        assert r.status_code in (200, 201)
        E["cont"] = r.json()["office_id"]; S["offices"].append(E["cont"])
        mine = requests.get(f"{API}/offices/mine", headers=E["h"], timeout=30).json()
        assert sorted(o["kind"] for o in mine) == ["contabil", "escritorio"]
        a = requests.post(f"{API}/espacos/ativo", headers=E["h"], json={"office_id": E["cont"]}, timeout=30)
        assert a.status_code == 200
        m = requests.get(f"{API}/office/members", headers=E["h"], timeout=30).json()
        assert m["office"]["kind"] == "contabil"
        assert all(x.get("user_id") == E["uid"] for x in m["members"])  # espaço próprio, sem vínculo com o escritório

    def test_contabil_sem_assinatura(self, E):
        sub = DB.subscriptions.find_one({"office_id": E["cont"]}, {"_id": 0})
        assert not sub or sub.get("status") != "ativa", sub

    def test_leitura_ia_mo08(self, E):
        h = {"Authorization": E["h"]["Authorization"], "X-Office-Id": E["cont"]}
        r = requests.post(f"{API}/office/leitura/ia", headers=h, files={"file": ("a.png", PNG, "image/png")}, data={"documento": "CNIS"}, timeout=60)
        assert r.status_code == 402 and _code(r) == "MO-08", r.text[:300]

    def test_motor_ler_mo08(self, E):
        h = {"Authorization": E["h"]["Authorization"], "X-Office-Id": E["cont"]}
        r = requests.post(f"{API}/office/motores/mapa-envelhecimento/ler", headers=h, files={"f": ("a.png", PNG, "image/png")}, timeout=60)
        assert r.status_code == 402 and _code(r) == "MO-08", r.text[:300]

    def test_motor_gratis_unico_depois_402(self, E):
        h = {**E["h"], "X-Office-Id": E["cont"]}
        r1 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=h, json={"dados": ENV_OK}, timeout=30)
        assert r1.status_code == 200, r1.text[:300]
        assert r1.json()["consumo"]["status"] == "gratis_unico"
        r2 = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=h, json={"dados": ENV_OK}, timeout=30)
        assert r2.status_code == 402, r2.text[:300]
        print("2nd run:", _code(r2))

    def test_juridico_nao_tem_motor_do_contador(self, E):
        # o espaço ativo vem da sessão: volta ao Jurídico e o motor contábil fica fora do perfil (TR-09)
        assert requests.post(f"{API}/espacos/ativo", headers=E["h"], json={"office_id": E["esc"]}, timeout=30).status_code == 200
        r = requests.post(f"{API}/office/motores/mapa-envelhecimento", headers=E["h"], json={"dados": ENV_OK}, timeout=30)
        assert r.status_code == 403 and _code(r) == "TR-09", r.text[:300]

    def test_volta_juridico_sem_criar(self, E):
        r = requests.post(f"{API}/me/perfil-inicial", headers=E["h"], json={"perfil": "escritorio"}, timeout=30)
        assert r.json()["espaco"] == E["esc"]
        m = requests.get(f"{API}/office/members", headers=E["h"], timeout=30).json()
        assert m["office"]["kind"] == "escritorio"
        assert len(requests.get(f"{API}/offices/mine", headers=E["h"], timeout=30).json()) == 2
