# Iteração 253: calibração — "Apontar onde ler" (POST /api/admin/calibracao/apontar), GET com 'linhas'/'local', _local_txt no prompt.
# Autolimpante: snapshot dos docs tocados em bases_calibracao; restaura exatamente no fim (apaga só os criados aqui).
import os
import sys

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CNIS, PPP = "03_protocolo_cnis", "04_protocolo_ppp"


def _login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def admin():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def snap(admin):
    g = requests.get(f"{BASE}/api/admin/calibracao", headers=admin, timeout=30).json()
    ppp_cod = next(x["codigo"] for x in g[PPP]["linhas"] if not DB.bases_calibracao.find_one({"aba": PPP, "codigo": x["codigo"]}))
    keys = [(CNIS, "CN-01"), (CNIS, "CN-06"), (PPP, ppp_cod)]
    orig = {k: DB.bases_calibracao.find_one({"aba": k[0], "codigo": k[1]}) for k in keys}
    yield {"ppp": ppp_cod, "orig": orig}
    for (aba, cod), d in orig.items():
        if d is None:
            DB.bases_calibracao.delete_one({"aba": aba, "codigo": cod})
        else:
            DB.bases_calibracao.replace_one({"_id": d["_id"]}, d)


class TestApontar:
    def test_get_linhas_por_aba(self, admin):
        r = requests.get(f"{BASE}/api/admin/calibracao", headers=admin, timeout=30)
        assert r.status_code == 200
        d = r.json()
        for aba in (CNIS, PPP):
            assert isinstance(d[aba]["linhas"], list) and d[aba]["linhas"]
            assert {"codigo", "bloco"} <= set(d[aba]["linhas"][0])
        assert any(x["codigo"] == "CN-01" for x in d[CNIS]["linhas"])

    def test_apontar_quarentena_existente(self, admin, snap):
        orig = snap["orig"][(CNIS, "CN-01")]
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", headers=admin, timeout=30,
                          json={"aba": CNIS, "codigo": "CN-01", "pagina": 2, "x": 0.12345, "y": 0.5})
        assert r.status_code == 200, r.text
        p = r.json()["ponto"]
        assert p["local"] == {"pagina": 2, "x": 0.123, "y": 0.5}
        assert p["status"] == (orig["status"] if orig else "quarentena")
        if orig:  # rótulo/descrição não mudam quando não enviados
            assert p.get("descricao") == orig.get("descricao") and p.get("rotulo_ancora") == orig.get("rotulo_ancora")
        g = requests.get(f"{BASE}/api/admin/calibracao", headers=admin, timeout=30).json()
        pr = next(x for x in g[CNIS]["propostas"] if x["codigo"] == "CN-01")
        assert pr["local"]["pagina"] == 2 and "_id" not in pr

    def test_apontar_aprovado_continua_aprovado(self, admin, snap):
        orig = snap["orig"][(CNIS, "CN-06")]
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", headers=admin, timeout=30,
                          json={"aba": CNIS, "codigo": "CN-06", "pagina": 1, "x": 0.3, "y": 0.4})
        assert r.status_code == 200
        if orig and orig.get("status") == "aprovado":
            assert r.json()["ponto"]["status"] == "aprovado"

    def test_apontar_novo_ppp_com_rotulo(self, admin, snap):
        cod = snap["ppp"]
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", headers=admin, timeout=30,
                          json={"aba": PPP, "codigo": cod, "pagina": 1, "x": 1, "y": 0, "rotulo_ancora": "  TEST_rotulo  ", "descricao": "TEST_desc"})
        assert r.status_code == 200
        p = r.json()["ponto"]
        assert p["status"] == "quarentena" and p["rotulo_ancora"] == "TEST_rotulo" and p["descricao"] == "TEST_desc"
        assert p["local"] == {"pagina": 1, "x": 1.0, "y": 0.0}

    @pytest.mark.parametrize("body,detail", [
        ({"aba": CNIS, "codigo": "XX-99", "pagina": 1, "x": 0.5, "y": 0.5}, "codigo_invalido"),
        ({"aba": "99_aba", "codigo": "CN-01", "pagina": 1, "x": 0.5, "y": 0.5}, "aba_invalida"),
        ({"aba": PPP, "codigo": "CN-01", "pagina": 1, "x": 0.5, "y": 0.5}, "codigo_invalido"),
        ({"aba": CNIS, "codigo": "CN-01", "pagina": 1, "x": 1.5, "y": 0.5}, None),
        ({"aba": CNIS, "codigo": "CN-01", "pagina": 0, "x": 0.5, "y": 0.5}, None),
        ({"aba": CNIS, "codigo": "CN-01", "pagina": 1, "x": None, "y": 0.5}, None),
    ])
    def test_apontar_422(self, admin, body, detail):
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", headers=admin, json=body, timeout=30)
        assert r.status_code == 422
        if detail:
            assert r.json()["detail"] == detail

    def test_apontar_403_nao_admin(self):
        h = _login("test_owner_desat@exemplo.com", "Teste123!")
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", headers=h, timeout=30,
                          json={"aba": CNIS, "codigo": "CN-01", "pagina": 1, "x": 0.5, "y": 0.5})
        assert r.status_code == 403
        assert requests.get(f"{BASE}/api/admin/calibracao", headers=h, timeout=30).status_code == 403

    def test_apontar_401_sem_token(self):
        r = requests.post(f"{BASE}/api/admin/calibracao/apontar", timeout=30, json={"aba": CNIS, "codigo": "CN-01", "pagina": 1, "x": 0.5, "y": 0.5})
        assert r.status_code in (401, 403)


class TestLocalTxt:
    def test_local_txt(self):
        sys.path.insert(0, "/app/backend")
        from server import _local_txt
        assert _local_txt(None) == "" and _local_txt("x") == ""
        t = _local_txt({"pagina": 2, "x": 0.123, "y": 0.5})
        assert "página 2" in t and "12% da esquerda" in t and "50% do topo" in t
