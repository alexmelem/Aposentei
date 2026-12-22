# iter438: reteste dos 3 bugs da iter437 (upload HISCRE no caso do escritório, valor da causa na petição, usar serviço peca-judicial), dedupe HISCRE por mês e prescrição proporcional
import hashlib
import io
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
OFF = "of_demo_escritorio"
BASE = {"der": "2019-03-10", "ate": "2026-12-31", "rmi": 2000, "citacao": "2020-06-01", "honorarios_pct": 10, "sentenca": "2025-06-30"}


def _brl(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pdf(linhas) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for ln in linhas:
        c.drawString(40, y, ln)
        y -= 16
    c.save()
    return buf.getvalue()


def _pdf_text(b: bytes) -> list:
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages]


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    assert r.status_code == 200, r.text
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30).status_code == 200
    out = {"H": H, "docs": [], "pecas": [], "keys": []}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_ i438 Cliente"}, timeout=30)
    assert cli.status_code in (200, 201), cli.text
    out["cli"] = cli.json()["client_id"]
    cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": out["cli"], "title": "TEST_i438 caso"}, timeout=30)
    assert cs.status_code in (200, 201), cs.text
    out["caso"] = cs.json()["case_id"]
    yield out
    for p in out["pecas"]:
        _db.pecas.delete_one({"peca_id": p, "office_id": OFF})
        _db.peca_downloads.delete_many({"peca_id": p})
    _db.atrasados_calc.delete_many({"chave": f"o:{OFF}", "caso_id": out["caso"]})
    _db.pecas.delete_many({"office_id": OFF, "case_id": out["caso"]})  # caso TEST_ criado aqui
    requests.delete(f"{API}/office/cases/{out['caso']}", headers=H, timeout=30)
    for d in out["docs"]:
        _db.office_client_docs.delete_one({"doc_id": d, "client_id": out["cli"]})
        _db.consumos.delete_many({"office_id": OFF, "key": f"leitura:{hashlib.sha256(d.encode()).hexdigest()[:24]}"})
    for k in out["keys"]:
        _db.consumos.delete_many({"office_id": OFF, "key": f"svc:{k}"})
    requests.delete(f"{API}/office/clients/{out['cli']}", headers=H, timeout=30)


def _atr(ctx, body):
    return requests.post(f"{API}/casos/{ctx['caso']}/atrasados", headers=ctx["H"], json=body, timeout=180)


def _up(ctx, linhas, nome):
    up = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], data={"kind": "extrato_pagamento"},
                       files={"file": (nome, _pdf(linhas), "application/pdf")}, timeout=90)
    if up.status_code == 200 and up.json().get("doc_id"):
        ctx["docs"].append(up.json()["doc_id"])
    return up


def _apagar_docs(ctx):
    for d in ctx["docs"]:
        _db.office_client_docs.update_one({"doc_id": d}, {"$set": {"deleted_at": datetime.now(timezone.utc)}})


# Bug 1: upload do HISCRE no caso do escritório + leitura pela IA
class TestBug1Hiscre:
    def test_upload_vazio_nao_grava_nem_cobra(self, ctx):
        up = _up(ctx, [f"TEST_ documento sem tabela {uuid.uuid4().hex}"], "TEST_vazio.pdf")
        assert up.status_code == 200, up.text
        did = up.json()["doc_id"]
        d = _db.office_client_docs.find_one({"doc_id": did}, {"_id": 0})
        assert d and d["kind"] == "extrato_pagamento" and d["client_id"] == ctx["cli"]
        r = _atr(ctx, BASE)
        assert r.status_code == 200, r.text
        assert r.json()["total_descontado"] == 0
        d = _db.office_client_docs.find_one({"doc_id": did}, {"_id": 0})
        assert (d.get("leitura_ext") or {}).get("ilegivel") and not (d.get("leitura_ext") or {}).get("meses"), d.get("leitura_ext")  # marcado: não volta à IA
        h = hashlib.sha256(did.encode()).hexdigest()[:24]
        assert not _db.consumos.find_one({"office_id": OFF, "key": f"leitura:{h}"})
        _apagar_docs(ctx)

    def test_upload_real_ia_desconta(self, ctx):
        linhas = ["INSTITUTO NACIONAL DO SEGURO SOCIAL - HISTORICO DE CREDITOS (HISCRE)", "Beneficio: 31/6123456789 AUXILIO-DOENCA PREVIDENCIARIO",
                  "Titular: TEST MARIA DA SILVA", "Competencia   Periodo                 Valor Bruto   Descontos   Liquido   Data pagto",
                  "01/2020       01/01/2020 a 31/01/2020  R$ 700,00     R$ 0,00     R$ 700,00   10/02/2020",
                  "02/2020       01/02/2020 a 29/02/2020  R$ 700,00     R$ 0,00     R$ 700,00   10/03/2020",
                  "03/2020       01/03/2020 a 31/03/2020  R$ 700,00     R$ 0,00     R$ 700,00   10/04/2020", "Situacao: PAGO"]
        up = _up(ctx, linhas, "TEST_hiscre_real.pdf")
        assert up.status_code == 200, up.text
        did = up.json()["doc_id"]
        r = _atr(ctx, BASE)
        assert r.status_code == 200, r.text
        j = r.json()
        d = _db.office_client_docs.find_one({"doc_id": did}, {"_id": 0})
        print("LEITURA:", d.get("leitura_ext"), "HISCRE:", j["hiscre"], "DESC:", j["total_descontado"])
        assert d.get("leitura_ext") and d["leitura_ext"].get("meses"), "IA nao leu o HISCRE"
        p = {x["competencia"]: x for x in j["parcelas"] if x["tipo"] == "Benefício"}
        assert p["02/2020"]["descontado"] == 700, p["02/2020"]
        assert j["hiscre"]["meses_descontados"] >= 3
        # segunda conta: usa a leitura já gravada (não cobra de novo)
        n1 = _db.consumos.count_documents({"office_id": OFF, "key": {"$regex": "^leitura:"}})
        assert _atr(ctx, BASE).json()["total_descontado"] == j["total_descontado"]
        assert _db.consumos.count_documents({"office_id": OFF, "key": {"$regex": "^leitura:"}}) == n1
        _apagar_docs(ctx)


# Dedupe por mês (maior valor entre extratos) e prescrição proporcional
class TestDedupePrescricao:
    def test_dedupe_max_por_mes(self, ctx):
        ids = []
        meses = [[{"competencia": "02/2020", "bruto": 250}, {"competencia": "02/2020", "bruto": 250}, {"competencia": "03/2020", "bruto": 300}],
                 [{"competencia": "02/2020", "bruto": 400}, {"competencia": "03/2020", "bruto": 450}, {"competencia": "13/2020", "bruto": 100}]]
        for i, m in enumerate(meses):
            d = f"TEST_doc{uuid.uuid4().hex[:8]}"
            _db.office_client_docs.insert_one({"doc_id": d, "office_id": OFF, "client_id": ctx["cli"], "kind": "extrato_pagamento", "deleted_at": None,
                                               "filename": f"TEST_h{i}.pdf", "created_at": datetime.now(timezone.utc), "leitura_ext": {"beneficio": "TEST_B", "meses": m}})
            ids.append(d)
        ctx["docs"] += ids
        r = _atr(ctx, BASE)
        assert r.status_code == 200, r.text
        j = r.json()
        p = {x["competencia"]: x for x in j["parcelas"] if x["tipo"] == "Benefício"}
        t13 = {x["competencia"]: x for x in j["parcelas"] if x["tipo"] == "13º salário"}
        assert p["02/2020"]["descontado"] == 500  # 250+250 no mesmo extrato > 400 do outro
        assert p["03/2020"]["descontado"] == 450
        assert t13["12/2020"]["descontado"] == 100
        assert j["hiscre"]["extratos"] == 2
        _apagar_docs(ctx)

    def test_prescricao_mes_proporcional(self, ctx):
        r = _atr(ctx, {**BASE, "ajuizamento": "2024-09-15", "descontar": False})
        assert r.status_code == 200, r.text
        p = {x["competencia"]: x for x in r.json()["parcelas"] if x["tipo"] == "Benefício"}
        assert p["08/2019"]["prescrito"] is True
        assert p["09/2019"]["prescrito"] is False
        cheio = p["10/2019"]["valor"]
        assert abs(p["09/2019"]["valor"] - cheio * 16 / 30) < 0.02, (p["09/2019"], cheio)


# Bug 3 + Bug 2: usar o serviço (cobrado como acao-justica) e gerar a petição com o valor da causa
class TestBug3Bug2Peca:
    def test_usar_servico(self, ctx):
        key = f"TEST_i438_{uuid.uuid4().hex[:10]}"
        ctx["keys"].append(key)
        r = requests.post(f"{API}/espaco/servico/peca-judicial-previdenciaria/usar", headers=ctx["H"], json={"key": key}, timeout=30)
        assert r.status_code == 200, r.text
        c = r.json()["consumo"]
        print("CONSUMO:", c)
        ctx["consumo"] = c
        assert c["status"] in ("debitado", "ilimitado", "ilimitado_extra", "teste_gratis", "isento"), c
        if c["status"] != "isento":
            assert _db.consumos.find_one({"key": f"svc:{key}", "servico": "acao-justica"}), "consumo nao gravado como acao-justica"
        r2 = requests.post(f"{API}/espaco/servico/peca-judicial-previdenciaria/usar", headers=ctx["H"], json={"key": key}, timeout=30)
        assert r2.status_code == 200 and r2.json()["consumo"].get("repetido") in (True, None) or r2.json()["consumo"]["status"] == "isento", r2.text

    def test_gerar_peca_job_valor_causa(self, ctx):
        a = _atr(ctx, {**BASE, "descontar": False})
        assert a.status_code == 200
        vc = _brl(a.json()["valor_causa"])
        r = requests.post(f"{API}/office/cases/{ctx['caso']}/pecas/job", headers=ctx["H"], timeout=60, json={
            "slug": "peca-judicial-previdenciaria",
            "relato": "TEST_ Segurada teve aposentadoria por idade negada na DER de 10/03/2019; cumpria carência e idade. Pede concessão e atrasados."})
        assert r.status_code == 200, r.text
        jid = r.json()["job_id"]
        j = {}
        for _ in range(40):
            time.sleep(6)
            j = requests.get(f"{API}/pecas/job/{jid}", headers=ctx["H"], timeout=30).json()
            if j.get("estado") != "gerando":
                break
        assert j.get("estado") == "pronto", j
        pid = j["peca_id"]
        ctx["pecas"].append(pid)
        d = _db.pecas.find_one({"peca_id": pid}, {"_id": 0})
        sec = [s for s in d.get("secoes") or [] if s.get("titulo") == "Valor da causa"]
        print("SECOES:", [s.get("titulo") for s in d.get("secoes") or []], "PEND:", d.get("pendencias"))
        assert sec, "sem secao Valor da causa"
        txt = " ".join(sec[0].get("paragrafos") or [])
        assert "Dá-se à causa o valor de R$" in txt and vc in txt, txt
        assert not any("valor da causa" in str(x).lower() for x in d.get("pendencias") or [])
        f = requests.get(f"{API}/office/pecas/{pid}/arquivo", params={"formato": "pdf"}, headers=ctx["H"], timeout=120)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
        pages = _pdf_text(f.content)
        assert any("Cálculo de atrasados" in p for p in pages[1:])
        assert any(vc in p for p in pages)

    def test_job_sem_auth(self, ctx):
        r = requests.post(f"{API}/office/cases/{ctx['caso']}/pecas/job", json={"slug": "peca-judicial-previdenciaria", "relato": "x"}, timeout=30)
        assert r.status_code in (401, 403)
