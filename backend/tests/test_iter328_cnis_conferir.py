# Iter328: CNIS anexado não grava nada sem conferência (salários/períodos), prévia com nascimento, incluir-cnis parcial, kinds do escritório (CD-03)
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
B = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
ST = "/tmp/ui_iter327.json"
PDF = "/tmp/real/cnis.pdf"


def _s():
    if not os.path.exists(ST):
        pytest.skip("rode setup_iter327.py setup")
    return json.load(open(ST))


def _h(k):
    s = _s()[k]
    h = {"Authorization": f"Bearer {s['token']}"}
    if s.get("office_id") and k != "cons":
        h["X-Office-Id"] = s["office_id"]
    return h


def _caso(k):
    return "meu-caso" if k == "cons" else _s()[k]["case_id"]


def _up(k, kind="cnis", nome="cnis.pdf"):
    with open(PDF, "rb") as f:
        return requests.post(f"{B}/casos/{_caso(k)}/documentos", headers=_h(k), files={"file": (nome, f, "application/pdf")}, data={"kind": kind}, timeout=120)


@pytest.mark.parametrize("k", ["cons", "esc"])
class TestCnisConferir:
    # Upload CNIS -> lido, vínculos > 0
    def test_01_upload(self, k):
        r = _up(k)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["kind"] == "cnis" and d["lido"] is True and d["vinculos"] > 0, d

    # HIGH 1: GET salários não grava/preenche CNIS
    def test_02_salarios_vazio(self, k):
        r = requests.get(f"{B}/casos/{_caso(k)}/salarios", headers=_h(k), timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["itens"] == []
        r2 = requests.get(f"{B}/casos/{_caso(k)}/salarios", headers=_h(k), timeout=60)
        assert r2.json()["itens"] == []

    # HIGH 2: GET períodos não mostra CNIS automaticamente
    def test_03_periodos_vazio(self, k):
        r = requests.get(f"{B}/casos/{_caso(k)}/periodos", headers=_h(k), timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["periodos"] == []

    # Prévia: todos novos e nascimento AAAA-MM-DD
    def test_04_previa(self, k):
        p = requests.get(f"{B}/casos/{_caso(k)}/periodos/previa-cnis", headers=_h(k), timeout=60).json()
        assert p["lidos"] > 1 and len(p["novos"]) == p["lidos"] and p["ja_incluidos"] == 0, p
        assert p["nascimento"] == "1962-10-19", p["nascimento"]

    # incluir 1 pid + usar_nascimento -> exatamente 1 período, nascimento gravado, resto na prévia
    def test_05_incluir_um(self, k):
        p = requests.get(f"{B}/casos/{_caso(k)}/periodos/previa-cnis", headers=_h(k), timeout=60).json()
        pid = p["novos"][0]["pid"]
        r = requests.post(f"{B}/casos/{_caso(k)}/periodos/incluir-cnis", headers=_h(k), json={"pids": [pid], "usar_nascimento": True}, timeout=60)
        assert r.status_code == 200, r.text
        assert len(r.json()["periodos"]) == 1
        g = requests.get(f"{B}/casos/{_caso(k)}/periodos", headers=_h(k), timeout=60).json()
        assert len(g["periodos"]) == 1 and g["nascimento"] == "1962-10-19", g.get("nascimento")
        p2 = requests.get(f"{B}/casos/{_caso(k)}/periodos/previa-cnis", headers=_h(k), timeout=60).json()
        assert p2["ja_incluidos"] == 1 and len(p2["novos"]) == p["lidos"] - 1 and p2["nascimento"] == ""

    # incluir de novo os restantes -> nada some
    def test_06_incluir_resto(self, k):
        p = requests.get(f"{B}/casos/{_caso(k)}/periodos/previa-cnis", headers=_h(k), timeout=60).json()
        r = requests.post(f"{B}/casos/{_caso(k)}/periodos/incluir-cnis", headers=_h(k), json={"pids": [x["pid"] for x in p["novos"]]}, timeout=60)
        assert r.status_code == 200
        assert len(r.json()["periodos"]) == p["lidos"]
        e = requests.post(f"{B}/casos/{_caso(k)}/periodos/incluir-cnis", headers=_h(k), json={"pids": []}, timeout=60)
        assert e.status_code == 422 and e.json()["detail"]["codigo"] == "TP-07"

    # salários continuam vazios até importar; importar preenche
    def test_07_salarios_importar(self, k):
        assert requests.get(f"{B}/casos/{_caso(k)}/salarios", headers=_h(k), timeout=60).json()["itens"] == []
        r = requests.post(f"{B}/casos/{_caso(k)}/salarios/importar-cnis", headers=_h(k), timeout=120)
        assert r.status_code == 200, r.text
        assert len(r.json()["itens"]) > 0


class TestKindsEscritorio:
    # kind fora da pasta -> 422 CD-03
    def test_kind_fora(self):
        r = _up("esc", "declaracao_magisterio", "decl.pdf")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CD-03", r.text

    @pytest.mark.parametrize("kind,esp", [("rg", "rg_cpf"), ("cnh", "rg_cpf"), ("cpf", "rg_cpf"), ("laudo", "laudos")])
    def test_kind_map(self, kind, esp):
        r = _up("esc", kind, f"{kind}.pdf")
        assert r.status_code == 200, r.text
        assert r.json()["kind"] == esp and r.json()["lido"] is False

    # sem token -> 401
    def test_sem_token(self):
        with open(PDF, "rb") as f:
            r = requests.post(f"{B}/casos/meu-caso/documentos", files={"file": ("c.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=60)
        assert r.status_code in (401, 403)
