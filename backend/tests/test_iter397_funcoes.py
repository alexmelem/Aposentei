# Iter397: Serviços por Função (GET/PUT /api/office/funcoes, barreira PF-01) — usa /tmp/iter336.json (ui_setup_iter336_apoio.py setup)
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
AREAS = ["servicos", "agenda", "crm", "whatsapp", "financeiro", "fiscal", "folha", "fornecedores", "relatorios", "publicacoes"]


@pytest.fixture(scope="module")
def toks():
    if not os.path.exists("/tmp/iter336.json"):
        pytest.skip("rode ui_setup_iter336_apoio.py setup")
    d = json.load(open("/tmp/iter336.json"))
    return {"o": {"Authorization": f"Bearer {d['owner']['token']}"}, "a": {"Authorization": f"Bearer {d['apoio']['token']}"},
            "x": {"Authorization": f"Bearer {d['outro']['token']}"}}


def put(h, role, areas):
    return requests.put(f"{BASE_URL}/api/office/funcoes/{role}", headers=h, json={"areas": areas}, timeout=30)


# GET /office/funcoes
class TestFuncoesGet:
    def test_owner_get(self, toks):
        r = requests.get(f"{BASE_URL}/api/office/funcoes", headers=toks["o"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert [a["id"] for a in d["areas"]] == AREAS
        assert set(d["funcoes"].keys()) == {"advogado", "apoio", "compliance", "contabil"}
        assert d["minhas"] is None

    def test_apoio_get(self, toks):
        r = requests.get(f"{BASE_URL}/api/office/funcoes", headers=toks["a"], timeout=30)
        assert r.status_code == 200, r.text
        assert "funcoes" in r.json()

    def test_no_auth(self):
        r = requests.get(f"{BASE_URL}/api/office/funcoes", timeout=30)
        assert r.status_code in (401, 403)


# PUT /office/funcoes/{role}
class TestFuncoesPut:
    def test_non_owner_403(self, toks):
        assert put(toks["a"], "apoio", ["agenda"]).status_code == 403

    def test_invalid_area_422(self, toks):
        assert put(toks["o"], "apoio", ["agenda", "xyz"]).status_code == 422

    def test_role_proprietario_404(self, toks):
        assert put(toks["o"], "proprietario", ["agenda"]).status_code == 404

    def test_role_unknown_404(self, toks):
        assert put(toks["o"], "estagiario", ["agenda"]).status_code == 404

    def test_dedupe_sorted_and_reset(self, toks):
        r = put(toks["o"], "advogado", ["crm", "agenda", "crm"])
        assert r.status_code == 200 and r.json()["areas"] == ["agenda", "crm"]
        g = requests.get(f"{BASE_URL}/api/office/funcoes", headers=toks["o"], timeout=30).json()
        assert g["funcoes"]["advogado"] == ["agenda", "crm"]
        r = put(toks["o"], "advogado", None)
        assert r.status_code == 200 and r.json()["areas"] is None
        g = requests.get(f"{BASE_URL}/api/office/funcoes", headers=toks["o"], timeout=30).json()
        assert g["funcoes"]["advogado"] is None

    def test_empty_list_allowed(self, toks):
        r = put(toks["o"], "compliance", [])
        assert r.status_code == 200 and r.json()["areas"] == []
        put(toks["o"], "compliance", None)


# Barreira PF-01 por rota
class TestEnforcement:
    @pytest.fixture(autouse=True, scope="class")
    def restrict(self, toks):
        assert put(toks["o"], "apoio", ["agenda"]).status_code == 200
        yield
        put(toks["o"], "apoio", None)

    def test_agenda_ok(self, toks):
        r = requests.get(f"{BASE_URL}/api/office/agenda", headers=toks["a"], timeout=30)
        assert r.status_code == 200, r.text

    @pytest.mark.parametrize("path", ["/api/office/fornecedores", "/api/office/crm/estado", "/api/office/gestao/visao", "/api/office/crm/agenda",
                                      "/api/office/djen/publicacoes"])
    def test_blocked_pf01(self, toks, path):
        r = requests.get(f"{BASE_URL}{path}", headers=toks["a"], timeout=30)
        assert r.status_code == 403, f"{path} {r.status_code} {r.text[:200]}"
        assert r.json()["detail"]["codigo"] == "PF-01"

    def test_clients_open(self, toks):
        r = requests.get(f"{BASE_URL}/api/office/clients", headers=toks["a"], timeout=30)
        assert r.status_code == 200, r.text

    def test_members_areas(self, toks):
        a = requests.get(f"{BASE_URL}/api/office/members", headers=toks["a"], timeout=30)
        o = requests.get(f"{BASE_URL}/api/office/members", headers=toks["o"], timeout=30)
        assert a.status_code == 200 and a.json()["areas"] == ["agenda"]
        assert o.status_code == 200 and o.json()["areas"] is None

    def test_owner_not_blocked(self, toks):
        r = requests.get(f"{BASE_URL}/api/office/fornecedores", headers=toks["o"], timeout=30)
        assert r.status_code == 200, r.text

    def test_funcoes_minhas(self, toks):
        assert requests.get(f"{BASE_URL}/api/office/funcoes", headers=toks["a"], timeout=30).json()["minhas"] == ["agenda"]


# Comprovante público: token inválido
def test_comprovante_invalid_token():
    assert requests.get(f"{BASE_URL}/api/fornecedores/comprovante/abc", timeout=30).status_code == 404
    assert requests.get(f"{BASE_URL}/api/fornecedores/comprovante/{'x' * 32}", timeout=30).status_code == 404
