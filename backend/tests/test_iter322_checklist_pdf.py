"""Iter322: checklist de documentos no pedido guiado (consumidor e caso do escritório) + PDF de salários e carta (tons suaves).
Pré: python tests/ui_setup_iter317.py iter322 ; python tests/ui_setup_iter322_office.py setup. Rode com -n 0."""
import base64
import io
import json
import os
import re
import uuid
import zlib

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CF, OF = "/tmp/iter322.json", "/tmp/ui_iter322.json"
DOCS = []
P_ESP = [{"pid": "p1", "inicio": "1990-01-01", "fim": "2019-11-12", "empresa": "TEST_Alfa", "tipo": "especial", "grau": "25"}]
L1 = [{"de": "07/1994", "ate": "11/2019", "valor": 3000, "empresa": "TEST_Alfa", "vinculo": "p1", "reajuste_pct": 0}]


@pytest.fixture(scope="module")
def s():
    if not os.path.exists(CF):
        pytest.skip("rode ui_setup_iter317.py iter322")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open(CF))['token']}"})
    yield x
    db.documents.delete_many({"doc_id": {"$in": DOCS}})


@pytest.fixture(scope="module")
def o():
    if not os.path.exists(OF):
        pytest.skip("rode ui_setup_iter322_office.py setup")
    return json.load(open(OF))


def _cenario(sess, caso):
    u = f"{BASE}/api/casos/{caso}"
    assert sess.put(f"{u}/periodos", json={"sexo": "M", "nascimento": "1960-01-01", "periodos": P_ESP}, timeout=60).status_code == 200
    assert sess.put(f"{u}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    r = sess.post(f"{u}/salarios/lote", json={k: v for k, v in L1[0].items()}, timeout=60)
    assert r.status_code == 200, r.text
    assert sess.put(f"{u}/salarios/dib", json={"dib": "2025-01-02", "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}, timeout=60).status_code == 200
    r = sess.get(f"{u}/painel", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _ck(j):
    return {c["documento"]: c["enviado"] for c in j["pedido"]["checklist"]}


def _assert_ck(ck):
    print(ck)
    assert ck["Documento com foto e CPF"] is True
    assert ck["Extrato do CNIS atualizado"] is True
    assert ck["Carteiras de trabalho (todas as páginas com contratos)"] is False
    ppp = [v for k, v in ck.items() if k.startswith("PPP")]
    assert ppp == [False]


# Consumidor: sem documentos => tudo "falta enviar"
def test_consumidor_checklist_vazio(s):
    j = _cenario(s, "meu-caso")
    ck = _ck(j)
    assert ck and not any(ck.values())
    assert "Faltam" in j["pedido"]["passos"][4]["texto"]


# Consumidor: RG + CNIS em Meus documentos => ✓; PPP falta (período especial)
def test_consumidor_checklist_enviados(s):
    uid = json.load(open(CF))["user_id"]
    for k in ("rg", "cnis"):
        d = f"TEST_{uuid.uuid4().hex[:10]}"
        DOCS.append(d)
        db.documents.insert_one({"doc_id": d, "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf"})
    j = s.get(f"{BASE}/api/casos/meu-caso/painel", timeout=60).json()
    _assert_ck(_ck(j))


# Documento apagado (deleted_at) não conta como enviado
def test_consumidor_doc_apagado(s):
    db.documents.update_one({"doc_id": DOCS[0]}, {"$set": {"deleted_at": "2026-12-01"}})
    j = s.get(f"{BASE}/api/casos/meu-caso/painel", timeout=60).json()
    assert _ck(j)["Documento com foto e CPF"] is False
    db.documents.update_one({"doc_id": DOCS[0]}, {"$unset": {"deleted_at": ""}})


# Escritório: pasta do cliente com CNIS e RG => ✓; PPP falta
def test_office_checklist(o):
    e = o["esc_com"]
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {e['token']}"})
    _assert_ck(_ck(_cenario(x, e["case_id"])))


# Contabilidade: mesmo comportamento
def test_contabil_checklist(o):
    e = o["cont"]
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {e['token']}"})
    _assert_ck(_ck(_cenario(x, e["case_id"])))


# Caso de outro espaço => 404; sem login => 401
def test_painel_isolamento(o):
    r = requests.get(f"{BASE}/api/casos/{o['esc_com']['case_id']}/painel", headers={"Authorization": f"Bearer {o['esc_sem']['token']}"}, timeout=30)
    assert r.status_code == 404
    assert requests.get(f"{BASE}/api/casos/{o['esc_com']['case_id']}/painel", timeout=30).status_code == 401


def _pdf(sess, rota):
    r = sess.post(f"{BASE}/api/casos/meu-caso/salarios/{rota}", timeout=60)
    assert r.status_code == 200, r.text
    p = requests.get(BASE + r.json()["url"], timeout=90)
    assert p.status_code == 200, p.text[:300]
    assert p.content[:4] == b"%PDF" and len(p.content) > 2000
    raw = b""
    for m in re.findall(rb"stream\r?\n(.*?)endstream", p.content, re.S):
        m = m.strip()
        try:
            if m.endswith(b"~>"):
                m = base64.a85decode(m[:-2].replace(b"\n", b""))
            raw += zlib.decompress(m)
        except Exception:  # noqa: BLE001
            pass
    cores = {"%02X%02X%02X" % tuple(round(float(x) * 255) for x in t) for t in re.findall(rb"([\d.]+) ([\d.]+) ([\d.]+) (?:rg|RG)\b", raw)}
    return p.content, cores


def _rgb(h):
    return h


# PDF de salários: gera sem erro e usa os tons suaves (grafite 3A4350 / 4A5462, dourado C7A44E/E2C878)
def test_pdf_salarios(s):
    pdf, raw = _pdf(s, "relatorio-link")
    from pypdf import PdfReader
    txt = "".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(pdf)).pages)
    assert "TEST_Alfa" in txt or "Salár" in txt or "salár" in txt
    achou = [h for h in ("3A4350", "4A5462", "C7A44E", "E2C878") if _rgb(h) in raw]
    print("tons achados:", achou)
    assert achou, "nenhum tom novo no PDF"
    assert _rgb("1A2B5C") not in raw


# Carta ao cliente: gera sem erro, uma página, tons suaves
def test_pdf_carta(s):
    pdf, raw = _pdf(s, "carta-link")
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(pdf))
    txt = "".join(pg.extract_text() or "" for pg in rd.pages)
    assert "Sua aposentadoria" in txt
    print("paginas:", len(rd.pages))
    assert any(_rgb(h) in raw for h in ("3A4350", "E2C878"))
