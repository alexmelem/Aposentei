# Iter327: anexar documento no caso (CNIS) + prévias de períodos/salários + dados-documentos (consumidor e escritório)
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
PDF = "/tmp/real/cnis.pdf"
pytestmark = pytest.mark.xdist_group("iter327")


def H(k):
    return {"Authorization": f"Bearer {ST[k]['token']}"}


def up(k, caso, kind="cnis", path=PDF):
    with open(path, "rb") as f:
        return requests.post(f"{BASE}/casos/{caso}/documentos", headers=H(k), files={"file": (os.path.basename(path), f, "application/pdf")}, data={"kind": kind}, timeout=240)


# Consumidor (meu-caso)
class TestConsumidor:
    def test_01_previa_sem_cnis(self):
        r = requests.get(f"{BASE}/casos/meu-caso/periodos/previa-cnis", headers=H("cons"), timeout=60)
        assert r.status_code == 200, r.text
        assert r.json() == {"lidos": 0, "novos": [], "ja_incluidos": 0}

    def test_02_incluir_sem_marcar_422(self):
        r = requests.post(f"{BASE}/casos/meu-caso/periodos/incluir-cnis", headers=H("cons"), json={"pids": []}, timeout=60)
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "TP-07"

    def test_03_upload_cnis(self):
        r = up("cons", "meu-caso")
        print(r.status_code, r.text[:400])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["kind"] == "cnis" and j["doc_id"]
        assert j["lido"] is True and j["vinculos"] > 0

    def test_04_previa_e_incluir_parcial(self):
        r = requests.get(f"{BASE}/casos/meu-caso/periodos/previa-cnis", headers=H("cons"), timeout=120)
        assert r.status_code == 200
        p = r.json()
        print("lidos", p["lidos"], "novos", len(p["novos"]), p["novos"][:2])
        assert p["lidos"] > 1 and len(p["novos"]) == p["lidos"] and p["ja_incluidos"] == 0
        # nada gravado antes da confirmação
        g = requests.get(f"{BASE}/casos/meu-caso/periodos", headers=H("cons"), timeout=60).json()
        assert g["periodos"] == []
        pids = [x["pid"] for x in p["novos"][:2]]
        r2 = requests.post(f"{BASE}/casos/meu-caso/periodos/incluir-cnis", headers=H("cons"), json={"pids": pids}, timeout=120)
        assert r2.status_code == 200, r2.text
        assert len(r2.json()["periodos"]) == 2
        p2 = requests.get(f"{BASE}/casos/meu-caso/periodos/previa-cnis", headers=H("cons"), timeout=120).json()
        assert p2["ja_incluidos"] == 2 and len(p2["novos"]) == p["lidos"] - 2
        # GET persiste
        g = requests.get(f"{BASE}/casos/meu-caso/periodos", headers=H("cons"), timeout=60).json()
        assert len(g["periodos"]) == 2 and all(x["origem"] == "documento" for x in g["periodos"])

    def test_05_incluir_repetido_nao_duplica(self):
        p = requests.get(f"{BASE}/casos/meu-caso/periodos/previa-cnis", headers=H("cons"), timeout=120).json()
        r = requests.post(f"{BASE}/casos/meu-caso/periodos/incluir-cnis", headers=H("cons"), json={"pids": ["c1", "c2"]}, timeout=120)
        # c1/c2 já incluídos -> não estão em novos -> 422 (a menos que pids diferentes)
        novos = {x["pid"] for x in p["novos"]}
        if not ({"c1", "c2"} & novos):
            assert r.status_code == 422

    def test_06_salarios_previa(self):
        r = requests.get(f"{BASE}/casos/meu-caso/salarios/previa-cnis", headers=H("cons"), timeout=120)
        assert r.status_code == 200, r.text
        j = r.json()
        print({k: j[k] for k in ("total", "de", "ate")}, j["vinculos"][:3], j["amostra"][:2])
        assert set(j) >= {"total", "de", "ate", "vinculos", "amostra"}
        assert j["total"] > 0 and isinstance(j["amostra"], list)
        # prévia não grava
        s = requests.get(f"{BASE}/casos/meu-caso/salarios", headers=H("cons"), timeout=60)
        if s.status_code == 200:
            assert not (s.json().get("itens") or [])

    def test_07_salarios_importar(self):
        r = requests.post(f"{BASE}/casos/meu-caso/salarios/importar-cnis", headers=H("cons"), timeout=180)
        print(r.status_code, r.text[:300])
        assert r.status_code == 200

    def test_08_dados_documentos(self):
        r = requests.get(f"{BASE}/casos/meu-caso/dados-documentos", headers=H("cons"), timeout=120)
        assert r.status_code == 200
        j = r.json()
        print(j)
        assert "base_cnis" in j["campos"] and j["origem"]["base_cnis"] == "CNIS"
        assert "historico_resumo" in j["campos"]

    def test_09_sem_auth(self):
        r = requests.get(f"{BASE}/casos/meu-caso/dados-documentos", timeout=30)
        assert r.status_code in (401, 403)

    def test_10_caso_alheio_404(self):
        r = requests.get(f"{BASE}/casos/{ST['esc']['case_id']}/periodos/previa-cnis", headers=H("cons"), timeout=30)
        assert r.status_code == 404


# Escritório (advogado)
class TestEscritorio:
    def test_01_upload_cnis_escritorio(self):
        r = up("esc", ST["esc"]["case_id"])
        print(r.status_code, r.text[:400])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["kind"] == "cnis" and j["lido"] is True and j["vinculos"] > 0

    def test_02_doc_na_pasta_do_cliente(self):
        from pymongo import MongoClient
        load_dotenv("/app/backend/.env")
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        n = db.office_client_docs.count_documents({"office_id": ST["esc"]["office_id"], "client_id": ST["esc"]["client_id"], "kind": "cnis"})
        assert n >= 1
        assert db.documents.count_documents({"user_id": ST["esc"]["user_id"]}) == 0

    def test_03_previa_escritorio(self):
        c = ST["esc"]["case_id"]
        p = requests.get(f"{BASE}/casos/{c}/periodos/previa-cnis", headers=H("esc"), timeout=120).json()
        print("esc previa", p["lidos"], len(p["novos"]), p["ja_incluidos"])
        assert p["lidos"] > 0
        g = requests.get(f"{BASE}/casos/{c}/periodos", headers=H("esc"), timeout=60).json()
        print("esc periodos (auto)", len(g["periodos"]))

    def test_04_apoio_le_previa(self):
        r = requests.get(f"{BASE}/casos/{ST['esc']['case_id']}/periodos/previa-cnis", headers=H("apoio"), timeout=120)
        assert r.status_code == 200

    def test_05_outro_escritorio_404(self):
        r = up("cont", ST["esc"]["case_id"], kind="rg")
        assert r.status_code == 404

    def test_06_dados_documentos_escritorio(self):
        j = requests.get(f"{BASE}/casos/{ST['esc']['case_id']}/dados-documentos", headers=H("esc"), timeout=120).json()
        print(j)
        assert "base_cnis" in j["campos"]

    def test_07_salarios_previa_escritorio(self):
        r = requests.get(f"{BASE}/casos/{ST['esc']['case_id']}/salarios/previa-cnis", headers=H("esc"), timeout=120)
        assert r.status_code == 200 and r.json()["total"] > 0
