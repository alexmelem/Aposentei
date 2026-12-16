"""Iter316: Importar CNIS nos salários + Comparativo de regras / valor do benefício, via URL pública.
Pré: python tests/ui_setup_iter316.py (consumidor TEST_ com documento CNIS digital em cache). Rode com -n 0, na ordem."""
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"


@pytest.fixture(scope="module")
def s():
    if not os.path.exists("/tmp/ui316.json"):
        pytest.skip("rode ui_setup_iter316.py")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui316.json'))['token']}"})
    return x


def _ben(j, pref):
    return next(x for x in j["beneficios"]["itens"] if x["regra"].startswith(pref))


# CNIS: primeira abertura já traz salários de origem documento
def test_primeira_abertura_traz_cnis(s):
    j = s.get(f"{U}/salarios", timeout=60).json()
    docs = [x for x in j["itens"] if x["origem"] == "documento"]
    assert len(docs) == 24 and docs[0]["empresa"] == "TEST_ Empresa CNIS" and docs[0]["documento"].startswith("CNIS (TEST_cnis.pdf")
    assert len(j["originais_ids"]) == 24


# Importar mantém itens manuais (e manual na mesma competência/empresa prevalece)
def test_importar_mantem_manuais(s):
    j = s.get(f"{U}/salarios", timeout=60).json()
    itens = [x for x in j["itens"] if x["competencia"] != "01/2022"] + [
        {"sid": "m1", "competencia": "05/2021", "valor": 1999, "empresa": "TEST_Manual", "origem": "manual"},
        {"sid": "m2", "competencia": "01/2022", "valor": 3333, "empresa": "TEST_ Empresa CNIS", "origem": "manual"}]
    assert s.put(f"{U}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=60).status_code == 200
    r = s.post(f"{U}/salarios/importar-cnis", timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["importados"] == 24
    comp = {(x["competencia"], x["empresa"]): x for x in j["itens"]}
    assert comp[("05/2021", "TEST_Manual")]["valor"] == 1999
    assert comp[("01/2022", "TEST_ Empresa CNIS")]["valor"] == 3333 and comp[("01/2022", "TEST_ Empresa CNIS")]["origem"] == "manual"
    assert len(j["itens"]) == 25  # 23 do CNIS + 2 manuais, sem duplicar 01/2022
    # importar 2x é idempotente
    assert len(s.post(f"{U}/salarios/importar-cnis", timeout=60).json()["itens"]) == 25


# Comparativo: homem 1955, 2000-2024, 3000 => Idade urbana 70%, uma única melhor
def test_comparativo_idade_urbana(s):
    assert s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": "1955-01-01", "periodos": [{"pid": "p1", "inicio": "2000-01-01", "fim": "2024-12-31", "empresa": "Alfa"}]}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    r = s.post(f"{U}/salarios/lote", json={"de": "01/2000", "ate": "12/2024", "valor": 3000, "empresa": "Alfa", "vinculo": "p1"}, timeout=60)
    assert r.status_code == 200
    j = s.get(f"{U}/salarios", timeout=60).json()
    b, idade = j["beneficios"], _ben(j, "Idade urbana")
    assert idade["cumpre"] and idade["coeficiente"] == 70.0 and b["corrigida"] is False
    assert idade["media"] == j["resumo"]["media_100"]
    esperado = min(max(round(idade["media"] * 0.7, 2), b["piso"]), b["teto"])
    assert abs(idade["valor"] - esperado) < 0.02
    assert sum(1 for x in b["itens"] if x["melhor"]) == 1 and b["melhor"] == idade["regra"] and idade["melhor"]
    assert all(x["falta"] for x in b["itens"] if not x["cumpre"])


# Com DIB: média corrigida e valor muda
def test_dib_corrigida(s):
    antes = _ben(s.get(f"{U}/salarios", timeout=60).json(), "Idade urbana")
    r = s.put(f"{U}/salarios/dib", json={"dib": "2025-01-15"}, timeout=90)
    assert r.status_code == 200, r.text
    j = r.json()
    b, idade = j["beneficios"], _ben(j, "Idade urbana")
    assert b["corrigida"] is True and b["referencia"] == "2025-01-15"
    assert idade["media"] == j["correcao"]["media_100"] and idade["media"] > antes["media"]
    assert idade["valor"] != antes["valor"]
    assert b["piso"] == 1518.0 and b["teto"] > 8000  # mínimo e teto de 01/2025
    s.put(f"{U}/salarios/dib", json={"dib": ""}, timeout=60)


# Piso: salários no mínimo antigo => valor = salário mínimo
def test_piso(s):
    s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60)
    s.post(f"{U}/salarios/lote", json={"de": "01/2000", "ate": "12/2024", "valor": 151, "empresa": "Alfa", "vinculo": "p1", "limitar_minimo": True}, timeout=60)
    j = s.get(f"{U}/salarios", timeout=60).json()
    idade = _ben(j, "Idade urbana")
    assert idade["valor"] == j["beneficios"]["piso"] and idade["media"] * 0.7 < j["beneficios"]["piso"]


# Teto: 46 anos de contribuição (112%) com salários no teto => valor = teto
def test_teto(s):
    s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": "1955-01-01", "periodos": [{"pid": "p1", "inicio": "1980-01-01", "fim": "2026-11-30", "empresa": "Alfa"}]}, timeout=60)
    s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60)
    s.post(f"{U}/salarios/lote", json={"de": "01/2026", "ate": "11/2026", "valor": 100000, "empresa": "Alfa", "vinculo": "p1"}, timeout=60)
    j = s.get(f"{U}/salarios", timeout=60).json()
    b, idade = j["beneficios"], _ben(j, "Idade urbana")
    assert idade["coeficiente"] > 100 and idade["valor"] == b["teto"]
    da = _ben(j, "Direito adquirido")
    assert da["cumpre"] and da["valor"] <= b["teto"]
    assert sum(1 for x in b["itens"] if x["melhor"]) == 1


# PDF inclui as regras com valor
def test_pdf(s):
    link = s.post(f"{U}/salarios/relatorio-link", timeout=60).json()["url"]
    r = s.get(link if link.startswith("http") else f"{BASE}{link}", timeout=90)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    import io
    from pypdf import PdfReader
    txt = " ".join(" ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages).split())
    assert "MELHOR" in txt and "Idade urbana" in txt and "R$" in txt


# Sem auth / sem CNIS
def test_sem_auth_e_sem_cnis(s):
    assert requests.post(f"{U}/salarios/importar-cnis", timeout=30).status_code in (401, 403)
    assert requests.get(f"{BASE}/api/casos/TEST_caso_inexistente/salarios", headers=s.headers, timeout=30).status_code == 404


# Escritório: importa o CNIS lido do cliente do caso (office_client_cnis)
def test_escritorio_importa_cnis_do_cliente():
    import uuid
    from datetime import datetime, timezone
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    j = requests.post(f"{BASE}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()
    tok = j.get("token") or j.get("session_token")
    if not tok:
        pytest.skip("login do dono falhou")
    u = db.users.find_one({"email": "test_owner_desat@exemplo.com"})
    m = db.office_members.find_one({"user_id": u["user_id"], "status": "ativo"})
    caso, cli = f"TEST_c316_{uuid.uuid4().hex[:6]}", f"TEST_cli316_{uuid.uuid4().hex[:6]}"
    db.office_cases.insert_one({"case_id": caso, "office_id": m["office_id"], "title": "TEST_ 316", "client_id": cli, "created_at": datetime.now(timezone.utc)})
    h = {"Authorization": f"Bearer {tok}"}
    try:
        assert requests.post(f"{BASE}/api/casos/{caso}/salarios/importar-cnis", headers=h, timeout=30).status_code == 404
        db.office_client_cnis.insert_one({"office_id": m["office_id"], "client_id": cli, "doc_id": "TEST_doc316o",
                                          "leitura": {"vinculos": [{"empregador": "TEST_ Of", "remuneracoes": [{"competencia": "03/2024", "valor": 4000}, {"competencia": "04/2024", "valor": 4100}]}]}})
        g = requests.get(f"{BASE}/api/casos/{caso}/salarios", headers=h, timeout=30).json()
        assert [x["valor"] for x in g["itens"]] == [4000, 4100] and all(x["origem"] == "documento" for x in g["itens"])
        r = requests.post(f"{BASE}/api/casos/{caso}/salarios/importar-cnis", headers=h, timeout=30)
        assert r.status_code == 200 and r.json()["importados"] == 2
    finally:
        db.office_client_cnis.delete_one({"office_id": m["office_id"], "client_id": cli, "doc_id": "TEST_doc316o"})
        db.casos_salarios.delete_many({"caso_id": caso}); db.casos_periodos.delete_many({"caso_id": caso}); db.office_cases.delete_one({"case_id": caso})
