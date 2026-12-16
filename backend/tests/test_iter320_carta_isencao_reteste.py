"""Iter320: reteste do iter319 — isenção IR com muitos arquivos (máx 6, laudo primeiro), carta simples (1 página), recomendacao, coluna Empregador.
Pré: python tests/ui_setup_iter317.py (consumidor TEST_ novo em /tmp/ui317.json). Rode com -n 0."""
import io
import json
import os
import re
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from pypdf import PdfReader
from reportlab.pdfgen import canvas

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "isencao-ir-doenca-grave"
CRIADOS = {"docs": [], "pedido": None}


@pytest.fixture(scope="module")
def s():
    if not os.path.exists("/tmp/ui317.json"):
        pytest.skip("rode ui_setup_iter317.py")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui317.json'))['token']}"})
    yield x
    uid = json.load(open('/tmp/ui317.json'))['user_id']
    if CRIADOS["docs"]:
        db.documents.delete_many({"user_id": uid, "doc_id": {"$in": CRIADOS["docs"]}})
    if CRIADOS["pedido"]:
        db.servico_pedidos.delete_one({"_id": CRIADOS["pedido"]})
    for c in ("motor_autos", "motor_resultados", "consultas", "motor_leituras", "audit_log", "ilim_pf_usos"):
        db[c].delete_many({"user_id": uid})


def _cenario(s, nasc, periodos, lotes, sexo="M"):
    assert s.put(f"{U}/periodos", json={"sexo": sexo, "nascimento": nasc, "periodos": periodos}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    for lo in lotes:
        assert s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, **lo}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}, timeout=60).status_code == 200
    return s.get(f"{U}/salarios", timeout=60).json()


P1 = lambda ini, fim: [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa"}]
L1 = lambda de, ate, v=3000: [{"de": de, "ate": ate, "valor": v, "empresa": "TEST_Alfa", "vinculo": "p1"}]


def _carta(s):
    url = s.post(f"{U}/salarios/carta-link", timeout=60).json()["url"]
    p = requests.get(f"{BASE}{url}", timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    rd = PdfReader(io.BytesIO(p.content))
    return rd, " ".join((pg.extract_text() or "") for pg in rd.pages)


# Carta: quem já cumpre e a espera compensa em >120 meses => "Agora", 1 página, sem layout técnico
def test_carta_cumpre_agora(s):
    j = _cenario(s, "1958-03-01", P1("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"))
    md = j["beneficios"]["melhor_data"]
    print("melhor:", md.get("melhor"), "rec:", md.get("recomendacao"))
    rd, t = _carta(s)
    print(t)
    assert len(rd.pages) == 1
    up = t.upper()
    assert "AUDITORIA" not in up and "CONFERIDO" not in up and "PAINEL EXECUTIVO" not in up
    assert "Olá, TEST_" in t
    flat = re.sub(r"\s+", " ", t)
    if (md.get("melhor") or {}).get("compensa_em_meses", 0) > 120 or md.get("recomendacao") == "agora":
        assert md["recomendacao"] == "agora"
        assert re.search(r"Melhor data do pedido.{0,40}Agora", flat, re.S), flat[:600]
    assert "Equipe Aposentei!" in t
    # parágrafos únicos: nenhuma frase longa repetida
    frases = [f.strip() for f in re.split(r"[.!?]", flat) if len(f.strip()) > 40]
    assert len(frases) == len(set(frases)), [f for f in frases if frases.count(f) > 1]


def test_melhor_data_nota_fim_e_recomendacao(s):
    j = _cenario(s, "1958-03-01", P1("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"))
    md = j["beneficios"]["melhor_data"]
    assert md["fim_simulacao"] in md["nota"] and "recomendacao" in md


# Quem não cumpre: recomendacao None, carta cita a primeira data
def test_carta_nao_cumpre(s):
    j = _cenario(s, "1963-06-01", P1("1990-01-01", "2026-11-30"), L1("07/1994", "11/2026"))
    md = j["beneficios"]["melhor_data"]
    print("rec nao cumpre:", md.get("recomendacao"), md.get("primeira"))
    assert md.get("recomendacao") != "agora"
    rd, t = _carta(s)
    assert len(rd.pages) == 1 and md["primeira"]["mes"] in t


# Restituição: coluna Empregador (id vinculo) no esquema
def test_restituicao_esquema_coluna_empregador(s):
    r = s.get(f"{BASE}/api/motores/restituicao-teto/esquema", timeout=60)
    print(r.status_code, r.text[:300])
    assert '"vinculo"' in r.text and "Empregador" in r.text


def _pdf(txt):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i, ln in enumerate(txt.split("\n")):
        c.drawString(40, 800 - 16 * i, ln)
    c.save()
    return b.getvalue()


def _up(s, kind, nome, txt):
    r = s.post(f"{BASE}/api/upload", files={"file": (nome, _pdf(txt), "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])


INF = ("COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE - ANO-CALENDARIO {a}\nFonte pagadora: INSTITUTO NACIONAL DO SEGURO SOCIAL - CNPJ 29.979.036/0001-40\n"
       "Beneficiario: TEST_ Salarios Iter317\n3. Rendimentos tributaveis: aposentadoria R$ {r}\n5. Imposto sobre a renda retido na fonte: R$ {i}")


# Isenção IR: laudo + 6 informes + 2 declarações = 9 arquivos => auto usa 6, laudo incluído, sem leitura_falhou
def test_isencao_auto_muitos_documentos(s):
    uid = json.load(open('/tmp/ui317.json'))['user_id']
    CRIADOS["pedido"] = db.servico_pedidos.insert_one({"user_id": uid, "slug": SLUG, "status": "pago", "nome": "TEST_iter320"}).inserted_id
    _up(s, "laudo", "TEST_laudo.pdf", "LAUDO MEDICO PERICIAL\nPaciente: TEST_ Salarios Iter317\nDiagnostico: neoplasia maligna (CID C50) em 10/03/2022\nData do laudo: 15/04/2022")
    for a in range(2019, 2025):
        _up(s, "informe_rendimentos", f"TEST_informe_{a}.pdf", INF.format(a=a, r="48.000,00", i=f"3.{a - 2000}0,00"))
    for a in (2023, 2024):
        _up(s, "declaracao_ir", f"TEST_declaracao_{a}.pdf", f"DECLARACAO DE AJUSTE ANUAL - EXERCICIO {a + 1} ANO-CALENDARIO {a}\nRendimentos tributaveis: R$ 50.000,00")
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", timeout=240)
    j = r.json()
    print(r.status_code, json.dumps(j, ensure_ascii=False)[:1500])
    assert r.status_code == 200 and not j.get("erro"), j
    us = j["usados"]
    assert len(us) == 6 and "TEST_laudo.pdf" in us
    assert sum(1 for x in us if x.startswith("TEST_informe_")) == 4 and sum(1 for x in us if x.startswith("TEST_declaracao_")) == 1
    print("anos lidos:", [x.get("ano") for x in (j["dados"].get("linhas") or [])])
