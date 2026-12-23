# iter444: Aviso de Lei (GET/POST /api/admin/planejamento/lei-mudou) + gráfico antes/depois (atraso.antes/depois, complementacao.antes/depois)
# Restauração: python /app/backend/tests/snap_iter443_demo_plan.py save (antes) / restore (depois); limpeza: iter444_db_tool.py clean <motivos>
import os
import time

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
LEI = f"{API}/admin/planejamento/lei-mudou"
DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
OFF, CASO = "of_demo_escritorio", "cs_demo_escritorio"
URL = f"{API}/casos/{CASO}/planejamento"
SAL = f"{API}/casos/{CASO}/salarios"
CENS = [{"id": "parar", "nome": "TEST_ parar", "categoria": "parar", "salario": 0},
        {"id": "minimo", "nome": "TEST_ minimo", "categoria": "individual", "salario": 0}]
MOTIVO = f"TEST_ iter444 reforma {int(time.time())}"
load_dotenv('/app/backend/.env')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


@pytest.fixture(scope="module")
def demo():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login demo falhou {r.status_code}")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30).status_code == 200
    return {"H": H, "uid": r.json().get("user", {}).get("user_id")}


@pytest.fixture(scope="module")
def admin():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# ---------- Aviso de Lei ----------
class TestAvisoLei:
    def test_get_previa_admin(self, admin):
        r = requests.get(LEI, headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["planejamentos"], int) and isinstance(d["escritorios"], int) and isinstance(d["historico"], list)
        assert d["planejamentos"] == DB.casos_planejamento.count_documents({"por": {"$ne": None}})
        assert d["planejamentos"] >= 1 and d["escritorios"] >= 1

    def test_get_nao_admin_403_e_sem_token(self, demo):
        assert requests.get(LEI, headers=demo["H"], timeout=30).status_code == 403
        assert requests.get(LEI, timeout=30).status_code in (401, 403)

    def test_post_validacao(self, admin, demo):
        assert requests.post(LEI, headers=admin, json={"motivo": "abcd"}, timeout=30).status_code == 422
        assert requests.post(LEI, headers=admin, json={"motivo": "x" * 201}, timeout=30).status_code == 422
        assert requests.post(LEI, headers=admin, json={}, timeout=30).status_code == 422
        assert requests.post(LEI, headers=demo["H"], json={"motivo": MOTIVO}, timeout=30).status_code == 403

    def test_post_avisa_marca_e_historico(self, admin):
        esperado = DB.casos_planejamento.count_documents({"por": {"$ne": None}})
        n0 = DB.notifications.count_documents({"title": "Refazer o planejamento"})
        r = requests.post(LEI, headers=admin, json={"motivo": f"  {MOTIVO}  "}, timeout=120)
        assert r.status_code == 200, r.text
        assert r.json()["avisados"] == esperado
        assert DB.notifications.count_documents({"title": "Refazer o planejamento"}) - n0 == esperado
        nt = DB.notifications.find_one({"title": "Refazer o planejamento", "body": {"$regex": MOTIVO}}, {"_id": 0})
        assert nt and nt["url"].startswith("/planejamento?caso=") and nt["botao"] == "Abrir planejamento" and nt["kind"] == "info"
        print("notif:", nt["body"])
        p = DB.casos_planejamento.find_one({"caso_id": CASO, "chave": f"o:{OFF}"})
        assert p["lei_motivo"] == MOTIVO and p.get("lei_avisada_em")
        av = DB.plan_avisos_lei.find_one({"motivo": MOTIVO})
        assert av and av["avisados"] == esperado and av["motivo_n"] == MOTIVO.lower() and av["por"] == "equipe@inssfacil.com"
        h = requests.get(LEI, headers=admin, timeout=30).json()["historico"]
        assert h and h[0]["motivo"] == MOTIVO and h[0]["avisados"] == esperado and isinstance(h[0]["at"], str)

    def test_mesmo_motivo_409(self, admin):
        n0 = DB.notifications.count_documents({"title": "Refazer o planejamento"})
        for m in (MOTIVO, MOTIVO.upper(), MOTIVO.replace(" ", "   ")):
            r = requests.post(LEI, headers=admin, json={"motivo": m}, timeout=30)
            assert r.status_code == 409, (m, r.status_code)
            assert r.json()["detail"]["codigo"] == "PL-20"
        assert DB.notifications.count_documents({"title": "Refazer o planejamento"}) == n0


# ---------- Antes/Depois no gráfico ----------
@pytest.fixture
def periodo_curto():
    q = {"caso_id": CASO, "chave": f"o:{OFF}", "periodos.pid": "p2"}
    old = next(x["fim"] for x in DB.casos_periodos.find_one(q)["periodos"] if x["pid"] == "p2")
    DB.casos_periodos.update_one(q, {"$set": {"periodos.$.fim": "2026-05-31"}})
    yield
    DB.casos_periodos.update_one(q, {"$set": {"periodos.$.fim": old}})


class TestAntesDepois:
    def test_atraso_antes_depois(self, demo, periodo_curto):
        r = requests.put(URL, headers=demo["H"], json={"cenarios": CENS, "atraso": {"de": "04/2026", "ate": "08/2026", "salario": 0}}, timeout=180)
        assert r.status_code == 200, r.text
        a = r.json()["atraso"]
        print("atraso:", {k: a.get(k) for k in ("meses", "passa_a_ter", "adianta_meses", "ganho_mensal", "antes", "depois")})
        assert a["meses"] == 3
        assert a["depois"] and a["depois"]["valor"] > 0 and a["depois"]["data"]
        assert a["antes"] is None or (a["antes"]["valor"] > 0 and a["antes"]["data"])

    def test_complementacao_antes_depois(self, demo):
        s = requests.get(SAL, headers=demo["H"], timeout=60).json()
        itens = [x for x in (s.get("itens") or []) if not str(x.get("sid", "")).startswith("TEST_")]
        try:
            add = [{"sid": f"TEST_c{i}", "competencia": f"{m:02d}/2021", "valor": 500.0, "origem": "manual"} for i, m in enumerate((3, 4, 5))]
            assert requests.put(SAL, headers=demo["H"], json={"itens": itens + add}, timeout=120).status_code == 200
            c = requests.put(URL, headers=demo["H"], json={"cenarios": CENS, "atraso": None}, timeout=180).json()["complementacao"]
            print("complementacao:", {k: c.get(k) for k in ("meses", "passa_a_ter", "adianta_meses", "ganho_mensal", "antes", "depois")})
            assert c and c["meses"] == 3 and c["depois"] and c["depois"]["valor"] > 0
        finally:
            requests.put(SAL, headers=demo["H"], json={"itens": itens}, timeout=120)
