# iter429: owner admin seed (_seed_dono) and demo account with 3 Pro spaces (_seed_demo)
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')

OWNER = ("alexmelem@hotmail.com", "Melem2003!")
DEMO = ("revisao@aposentei.com", "Revisao2026")
TEAM = ("equipe@inssfacil.com", "EquipeINSS2026")


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    return r


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---- Owner admin
class TestOwnerAdmin:
    def test_owner_login_admin(self):
        r = _login(*OWNER)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("session_token")
        assert d["user"]["role"] == "admin"
        assert d["user"]["email"] == OWNER[0]

    def test_owner_admin_endpoint(self):
        tok = _login(*OWNER).json()["session_token"]
        r = requests.get(f"{BASE_URL}/api/admin/perfil-funcoes", headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text

    def test_owner_uppercase_email(self):
        r = _login("AlexMelem@Hotmail.com", OWNER[1])
        print("uppercase login status", r.status_code)
        assert r.status_code == 200

    def test_owner_wrong_password(self):
        r = _login(OWNER[0], "errada123")
        assert r.status_code in (400, 401)

    def test_team_admin_still_works(self):
        r = _login(*TEAM)
        assert r.status_code == 200, r.text
        assert r.json()["user"]["role"] == "admin"

    def test_non_admin_forbidden(self):
        tok = _login(*DEMO).json()["session_token"]
        r = requests.get(f"{BASE_URL}/api/admin/perfil-funcoes", headers=_h(tok), timeout=30)
        assert r.status_code in (401, 403)


# ---- Demo account
@pytest.fixture(scope="module")
def demo_tok():
    r = _login(*DEMO)
    if r.status_code != 200:
        pytest.skip(f"demo login failed {r.status_code}")
    return r.json()["session_token"]


class TestDemo:
    def test_demo_login(self):
        r = _login(*DEMO)
        assert r.status_code == 200, r.text
        assert r.json()["user"]["role"] == "user"

    def test_offices_mine(self, demo_tok):
        r = requests.get(f"{BASE_URL}/api/offices/mine", headers=_h(demo_tok), timeout=30)
        assert r.status_code == 200
        offs = {o["office_id"]: o for o in r.json()}
        for k in ("escritorio", "contabil", "empresa"):
            o = offs.get(f"of_demo_{k}")
            assert o, f"missing of_demo_{k}: {list(offs)}"
            assert o["kind"] == k
            assert o["role"] == "proprietario"

    @pytest.mark.parametrize("k", ["escritorio", "contabil", "empresa"])
    def test_space_pro(self, demo_tok, k):
        oid = f"of_demo_{k}"
        r = requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": oid}, headers=_h(demo_tok), timeout=30)
        assert r.status_code == 200, r.text
        le = requests.get(f"{BASE_URL}/api/espaco/leituras", headers=_h(demo_tok), timeout=30)
        assert le.status_code == 200, le.text
        assert le.json()["assinatura"] is True, le.json()
        bv = requests.get(f"{BASE_URL}/api/espaco/boas-vindas", headers=_h(demo_tok), timeout=30)
        assert bv.status_code == 200, bv.text
        assert bv.json()["assinatura"] is True
        assert bv.json()["perfil"] == k
        sv = requests.get(f"{BASE_URL}/api/espaco/servicos", headers=_h(demo_tok), timeout=60)
        assert sv.status_code == 200, sv.text
        body = sv.json()
        items = body if isinstance(body, list) else (body.get("servicos") or body.get("itens") or [])
        assert items, f"no services: {str(body)[:300]}"
        pode = [x for x in items if x.get("pode")]
        nao = [(x.get("slug"), x.get("codigo"), (x.get("texto") or "")[:60]) for x in items if not x.get("pode")]
        print(k, "services:", len(items), "pode:", len(pode), "blocked:", nao[:15])
        assert len(pode) > 0
        plano_locks = [x for x in nao if x[1] and str(x[1]).startswith(("TR-0", "PL", "AS"))]
        print(k, "plan-ish locks:", plano_locks)
