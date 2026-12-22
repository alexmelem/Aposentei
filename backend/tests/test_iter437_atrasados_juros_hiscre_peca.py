# iter437: atrasados com juros de mora desde a citação, honorários, desconto do HISCRE mês a mês, valor da causa, PDF e petição com o cálculo anexado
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


def _pdf_min(tag: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.drawString(40, 800, f"HISTORICO DE CREDITOS - HISCRE {tag}")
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
    out = {"H": H, "docs": [], "pecas": []}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_ i437 Cliente"}, timeout=30)
    assert cli.status_code in (200, 201), cli.text
    out["cli"] = cli.json()["client_id"]
    cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": out["cli"], "title": "TEST_i437 caso"}, timeout=30)
    assert cs.status_code in (200, 201), cs.text
    out["caso"] = cs.json()["case_id"]
    yield out
    for p in out["pecas"]:
        _db.pecas.delete_one({"peca_id": p, "office_id": OFF})
        _db.peca_downloads.delete_many({"peca_id": p})
    _db.atrasados_calc.delete_many({"chave": f"o:{OFF}", "caso_id": out["caso"]})
    _db.pecas.delete_many({"office_id": OFF, "case_id": out["caso"]})  # caso TEST_ criado aqui: nenhuma peça órfã
    requests.delete(f"{API}/office/cases/{out['caso']}", headers=H, timeout=30)
    for d in out["docs"]:
        _db.office_client_docs.delete_one({"doc_id": d, "client_id": out["cli"]})
    requests.delete(f"{API}/office/clients/{out['cli']}", headers=H, timeout=30)


def _atr(ctx, body):
    return requests.post(f"{API}/casos/{ctx['caso']}/atrasados", headers=ctx["H"], json=body, timeout=120)


def _months(a, b):
    return (b[0] - a[0]) * 12 + b[1] - a[1]


# Juros de mora, honorários e valor da causa
class TestJurosHonorarios:
    def test_juros_por_parcela(self, ctx):
        r = _atr(ctx, {**BASE, "descontar": False})
        assert r.status_code == 200, r.text
        j = r.json()
        ctx["base"] = j
        for k in ("total_juros", "honorarios", "honorarios_base", "total_geral", "vincendas_12", "valor_causa", "total_descontado", "hiscre"):
            assert k in j, k
        cit = (2020, 6)
        for x in j["parcelas"]:
            mm, yy = map(int, x["competencia"].split("/"))
            n = max(0, _months(max((yy, mm), cit), (2021, 11)))
            assert abs(x["juros"] - x["corrigido"] * 0.005 * n) <= 0.02, x
            if (yy, mm) >= (2021, 11):
                assert x["juros"] == 0, x
        assert abs(j["total_juros"] - sum(x["juros"] for x in j["parcelas"])) < 0.5
        assert j["total_juros"] > 0

    def test_honorarios_e_valor_causa(self, ctx):
        j = ctx["base"]
        base = sum(x["corrigido"] + x["juros"] for x in j["parcelas"] if not x["prescrito"]
                   and (int(x["competencia"][3:]), int(x["competencia"][:2])) <= (2025, 6))
        assert abs(j["honorarios_base"] - base) < 0.5
        assert abs(j["honorarios"] - base * 0.10) < 0.1
        assert abs(j["vincendas_12"] - 12 * j["valor_atual_mensal"]) < 0.02
        assert abs(j["valor_causa"] - (j["total_corrigido"] + j["total_juros"] + j["vincendas_12"])) < 0.02
        assert abs(j["total_geral"] - (j["total_corrigido"] + j["total_juros"] + j["honorarios"])) < 0.02

    def test_sem_citacao_sem_juros(self, ctx):
        r = _atr(ctx, {"der": "2019-03-10", "ate": "2026-12-31", "rmi": 2000, "descontar": False})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["total_juros"] == 0 and j["honorarios"] == 0
        assert abs(j["total_corrigido"] - ctx["base"]["total_corrigido"]) < 0.02

    def test_citacao_pos_2021_sem_juros(self, ctx):
        r = _atr(ctx, {**BASE, "citacao": "2022-03-01", "descontar": False})
        assert r.status_code == 200 and r.json()["total_juros"] == 0

    @pytest.mark.parametrize("campo,valor,cod", [("citacao", "2018-01-01", "AT-06"), ("citacao", "2027-02-01", "AT-06"),
                                                 ("sentenca", "2018-12-31", "AT-07"), ("sentenca", "2027-01-31", "AT-07")])
    def test_validacoes(self, ctx, campo, valor, cod):
        r = _atr(ctx, {**BASE, campo: valor})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == cod, r.text

    @pytest.mark.parametrize("pct", [-1, 31])
    def test_honorarios_fora_faixa(self, ctx, pct):
        assert _atr(ctx, {**BASE, "honorarios_pct": pct}).status_code == 422


# Desconto dos benefícios já pagos (HISCRE)
class TestHiscre:
    def test_upload_hiscre_caso_escritorio(self, ctx):
        up = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], data={"kind": "extrato_pagamento"},
                           files={"file": ("TEST_hiscre.pdf", _pdf_min(uuid.uuid4().hex), "application/pdf")}, timeout=60)
        if up.status_code == 200:
            ctx["docs"].append(up.json()["doc_id"])
        assert up.status_code == 200, up.text

    def test_desconto(self, ctx):
        ids = []
        for i in range(2):  # inserção direta (sem IA): mesmo formato que o upload gravaria na pasta do cliente
            d = f"TEST_doc{uuid.uuid4().hex[:8]}"
            _db.office_client_docs.insert_one({"doc_id": d, "office_id": OFF, "client_id": ctx["cli"], "kind": "extrato_pagamento", "deleted_at": None,
                                               "filename": f"TEST_hiscre{i}.pdf", "created_at": datetime.now(timezone.utc)})
            ids.append(d)
        for d in ctx["docs"]:  # o upload real (se funcionou) fica sem leitura para não gastar IA
            _db.office_client_docs.update_one({"doc_id": d}, {"$set": {"deleted_at": datetime.now(timezone.utc)}})
        ctx["docs"] += ids
        meses1 = [{"competencia": "01/2020", "bruto": 500}, {"competencia": "02/2020", "bruto": 500}, {"competencia": "03/2020", "bruto": 9999}]
        meses2 = [{"competencia": "02/2020", "bruto": 500}, {"competencia": "04/2020", "bruto": 300}]  # 02/2020 repetido: não desconta em dobro
        _db.office_client_docs.update_one({"doc_id": ids[0]}, {"$set": {"leitura_ext": {"beneficio": "TEST_ Auxilio-doenca 31/123", "meses": meses1}}})
        _db.office_client_docs.update_one({"doc_id": ids[1]}, {"$set": {"leitura_ext": {"beneficio": "TEST_ Auxilio-doenca 31/123", "meses": meses2}}})
        r = _atr(ctx, BASE)
        assert r.status_code == 200, r.text
        j = r.json()
        ctx["hj"] = j
        p = {x["competencia"]: x for x in j["parcelas"] if x["tipo"] == "Benefício"}
        assert p["01/2020"]["descontado"] == 500
        assert p["02/2020"]["descontado"] == 500
        assert p["03/2020"]["descontado"] == p["03/2020"]["valor"]  # min com a parcela
        assert p["03/2020"]["corrigido"] == 0
        assert p["04/2020"]["descontado"] == 300
        assert p["05/2020"]["descontado"] == 0
        assert j["hiscre"]["extratos"] == 2, j["hiscre"]
        assert j["hiscre"]["meses_descontados"] == 4
        assert j["hiscre"]["beneficios"] == ["TEST_ Auxilio-doenca 31/123"]
        assert abs(j["total_descontado"] - (1300 + p["03/2020"]["valor"])) < 0.02
        sem = _atr(ctx, {**BASE, "descontar": False}).json()
        assert j["total_corrigido"] < sem["total_corrigido"]

    def test_descontar_false(self, ctx):
        r = _atr(ctx, {**BASE, "descontar": False})
        assert r.status_code == 200 and r.json()["total_descontado"] == 0 and r.json()["hiscre"]["extratos"] == 0


def _hj(ctx):  # xdist loadscope distribui por classe: garante o cálculo com HISCRE neste worker
    if "hj" not in ctx:
        TestHiscre().test_desconto(ctx)
    return ctx["hj"]


# Último cálculo salvo e PDF
class TestUltimoPdf:
    def test_ultimo(self, ctx):
        _hj(ctx)
        _atr(ctx, BASE)
        r = requests.get(f"{API}/casos/{ctx['caso']}/atrasados/ultimo", headers=ctx["H"], timeout=30)
        assert r.status_code == 200, r.text
        c = r.json()["calculo"]
        assert c["pedido"]["citacao"] == "2020-06-01" and c["pedido"]["honorarios_pct"] == 10
        assert abs(c["valor_causa"] - ctx["hj"]["valor_causa"]) < 0.02
        assert c["descontado"] > 0 and "chave" not in c

    def test_ultimo_sem_auth(self, ctx):
        assert requests.get(f"{API}/casos/{ctx['caso']}/atrasados/ultimo", timeout=30).status_code in (401, 403)

    def test_pdf(self, ctx):
        _hj(ctx)
        r = requests.post(f"{API}/casos/{ctx['caso']}/atrasados/relatorio-link", headers=ctx["H"], json=BASE, timeout=120)
        assert r.status_code == 200, r.text
        pdf = requests.get(f"{BASE_URL}{r.json()['url']}", timeout=120)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        t = " ".join(_pdf_text(pdf.content))
        for s in ("Totais", "Valor da causa", "Juros de mora", "Honorários", "Benefícios já pagos (HISCRE)", "Descontado", "Fator", "Corrigido", "Situação", "Comp."):
            assert s.lower() in t.lower(), s
        vc = f"{ctx['hj']['valor_causa']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        assert vc in t


# Petição com o cálculo anexado (inserção direta da peça, sem IA)
class TestPecaAnexo:
    def test_arquivo_junta_atrasados(self, ctx):
        pid = f"pc_TEST{uuid.uuid4().hex[:8]}"
        ctx["pecas"].append(pid)
        u = _db.offices.find_one({"office_id": OFF}, {"_id": 0, "owner_id": 1, "owner_user_id": 1}) or {}
        _db.pecas.insert_one({"peca_id": pid, "user_id": u.get("owner_user_id"), "office_id": OFF, "case_id": ctx["caso"],
                              "slug": "peca-judicial-previdenciaria", "tipo": "peca_judicial", "versao": 1, "titulo": "TEST_ Petição inicial",
                              "secoes": [{"titulo": "Dos fatos", "paragrafos": ["TEST_ texto"]}], "texto": "TEST_ texto", "fatos": "", "aviso": "TEST_ aviso", "base_peca_id": None,
                              "created_at": datetime.now(timezone.utc), "atrasados": BASE})
        r = requests.get(f"{API}/office/pecas/{pid}/arquivo", params={"formato": "pdf"}, headers=ctx["H"], timeout=120)
        assert r.status_code == 200, r.text
        pages = _pdf_text(r.content)
        assert len(pages) >= 2
        assert "Cálculo de atrasados" not in pages[0] or len(pages) > 2
        assert any("Cálculo de atrasados" in p for p in pages[1:])
        assert any("Valor da causa" in p for p in pages[1:])


# Prescrição: parcelas prescritas fora dos totais e dos honorários
class TestPrescricao:
    def test_prescritas_fora(self, ctx):
        r = _atr(ctx, {**BASE, "ajuizamento": "2024-09-15", "descontar": False})
        assert r.status_code == 200, r.text
        j = r.json()
        pr = [x for x in j["parcelas"] if x["prescrito"]]
        assert pr and all((int(x["competencia"][3:]), int(x["competencia"][:2])) <= (2019, 9) for x in pr)
        vivas = [x for x in j["parcelas"] if not x["prescrito"]]
        assert abs(j["total_corrigido"] - sum(x["corrigido"] for x in vivas)) < 0.5
        assert abs(j["total_juros"] - sum(x["juros"] for x in vivas)) < 0.5


# Petição real gerada pela IA: fatos com VALOR DA CAUSA e peça com o cálculo
class TestPecaGerada:
    def test_gerar_peca(self, ctx):
        a = _atr(ctx, BASE)
        assert a.status_code == 200
        vc = f"{a.json()['valor_causa']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        cid = _db.consumos.insert_one({"office_id": OFF, "servico": "peca-judicial-previdenciaria", "status": "ilimitado", "at": datetime.now(timezone.utc),
                                       "key": f"TEST_i437_{uuid.uuid4().hex[:6]}"}).inserted_id  # crédito do serviço consumido (sem cobrança real)
        try:  # via job (a chamada síncrona passa do tempo do ingress e devolve 502, deixando a peça órfã)
            r = requests.post(f"{API}/office/cases/{ctx['caso']}/pecas/job", headers=ctx["H"], timeout=60, json={
                "slug": "peca-judicial-previdenciaria",
                "relato": "TEST_ Segurada teve aposentadoria por idade negada na DER de 10/03/2019; cumpria carência e idade. Pede concessão e atrasados."})
            assert r.status_code == 200, r.text
            j = {}
            for _ in range(45):
                time.sleep(6)
                j = requests.get(f"{API}/pecas/job/{r.json()['job_id']}", headers=ctx["H"], timeout=30).json()
                if j.get("estado") != "gerando":
                    break
        finally:
            _db.consumos.delete_one({"_id": cid})
        if j.get("peca_id"):
            ctx["pecas"].append(j["peca_id"])
        if j.get("estado") == "erro" and j.get("status") in (402, 409, 429, 502):
            pytest.skip(f"peca nao gerada: {j}")
        assert j.get("estado") == "pronto", j
        pid = j["peca_id"]
        d = _db.pecas.find_one({"peca_id": pid}, {"_id": 0, "fatos": 1, "atrasados": 1, "secoes": 1})
        assert "VALOR DA CAUSA" in d["fatos"] and vc in d["fatos"]
        assert d["atrasados"]["der"] == "2019-03-10" and d["atrasados"]["honorarios_pct"] == 10
        corpo = " ".join(" ".join(s.get("paragrafos") or []) for s in d.get("secoes") or [])
        print("VALOR NO CORPO:", vc in corpo, vc, [p[:300] for s in d.get("secoes") or [] for p in (s.get("paragrafos") or []) if "causa" in p.lower() or "R$" in p])
        f = requests.get(f"{API}/office/pecas/{pid}/arquivo", params={"formato": "pdf"}, headers=ctx["H"], timeout=120)
        assert f.status_code == 200
        pages = _pdf_text(f.content)
        assert any("Cálculo de atrasados" in p for p in pages[1:])
