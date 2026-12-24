"""Iter 453: conferência automática da NF do repasse, aprovar/recusar, CNPJ tomador, doc do indicador e ranking (via URL pública)."""
import io
import os
import uuid
import datetime
import pytest
import requests
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv("/app/frontend/.env")
B = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
DOC_IND = "52998224725"
TOMADOR = "29242165000151"
OUTRO_CNPJ = "11222333000181"


def tok(e, p):
    r = requests.post(f"{B}/auth/login", json={"email": e, "password": p}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def xml(valor, prest, toma):
    return (f"<CompNfse><Nfse><InfNfse><ValoresNfse><ValorLiquidoNfse>{valor}</ValorLiquidoNfse></ValoresNfse><Servico><Valores><ValorServicos>{valor}</ValorServicos></Valores></Servico>"
            f"<PrestadorServico><IdentificacaoPrestador><CpfCnpj><Cpf>{prest}</Cpf></CpfCnpj></IdentificacaoPrestador></PrestadorServico>"
            f"<TomadorServico><IdentificacaoTomador><CpfCnpj><Cnpj>{toma}</Cnpj></CpfCnpj></IdentificacaoTomador></TomadorServico></InfNfse></Nfse></CompNfse>").encode()


def pdf_nf(valor_txt, prest, toma):
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 800, "NOTA FISCAL DE SERVICOS ELETRONICA")
    c.drawString(50, 780, f"Prestador CPF: {prest}")
    c.drawString(50, 760, f"Tomador CNPJ: {toma}")
    c.drawString(50, 740, f"Valor total dos servicos: R$ {valor_txt}")
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def ctx():
    adm, cli = tok("equipe@inssfacil.com", "EquipeINSS2026"), tok("teste@inssfacil.com", "teste123")
    code = "TESTNF" + uuid.uuid4().hex[:4].upper()
    r = requests.post(f"{B}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "TEST_Ind Rank"})
    assert r.status_code == 200, r.text
    created = {"rids": [], "users": [], "pays": []}
    yield {"adm": adm, "cli": cli, "code": code, "created": created}
    db.rateios.delete_many({"code": code, "payment_id": {"$in": created["pays"]}})
    db.rateios.delete_many({"code": code})
    db.parceiro_repasses.delete_many({"repasse_id": {"$in": created["rids"]}})
    db.users.delete_many({"user_id": {"$in": created["users"]}})
    db.promo_codes.delete_one({"code": code})
    db.config.update_one({"_id": "repasses"}, {"$set": {"tomador_cnpj": TOMADOR}})


def novo_repasse(ctx, valor=12.5):
    rid = "rp_" + uuid.uuid4().hex[:12]
    ctx["created"]["rids"].append(rid)
    agora = datetime.datetime.now(datetime.timezone.utc)
    db.parceiro_repasses.insert_one({"repasse_id": rid, "code": ctx["code"], "mes": agora.strftime("%Y-%m"), "valor": valor, "status": "aguardando_nf", "criado_em": agora})
    return rid


def up(ctx, rid, data, ct="text/xml", name="nf.xml"):
    return requests.post(f"{B}/parceiro/repasses/{rid}/nf", headers=ctx["cli"], files={"file": (name, data, ct)}, timeout=90)


# --- Doc do indicador (owner only, DV) e PATCH da equipe
def test_doc_owner_only_and_validation(ctx):
    c = ctx["code"]
    assert requests.put(f"{B}/parceiro/codigos/{c}/doc", json={"doc": DOC_IND}).status_code == 401
    r = requests.put(f"{B}/parceiro/codigos/{c}/doc", headers=ctx["adm"], json={"doc": DOC_IND})
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "RP-01"
    r = requests.put(f"{B}/parceiro/codigos/{c}/doc", headers=ctx["cli"], json={"doc": "52998224724"})
    assert r.status_code == 400 and r.json()["detail"]["codigo"] == "RP-09"
    r = requests.put(f"{B}/parceiro/codigos/{c.lower()}/doc", headers=ctx["cli"], json={"doc": "11.222.333/0001-81"})
    assert r.status_code == 200 and r.json()["doc"] == "11.222.333/0001-81"


def test_admin_patch_parceiro_doc(ctx):
    c = ctx["code"]
    r = requests.patch(f"{B}/admin/promo-codes/{c}", headers=ctx["adm"], json={"parceiro_doc": "123.456.789-00"})
    assert r.status_code == 400 and r.json()["detail"]["codigo"] == "RP-09"
    r = requests.patch(f"{B}/admin/promo-codes/{c}", headers=ctx["adm"], json={"parceiro_doc": "529.982.247-25"})
    assert r.status_code == 200, r.text
    res = requests.get(f"{B}/parceiro/resumo", headers=ctx["cli"]).json()
    cc = next(x for x in res["codigos"] if x["code"] == c)
    assert cc["doc"] == "529.982.247-25"


# --- Conferência: mismatch prestador -> em análise, admins avisados, sem PIX; partner não vê conferência
def test_mismatch_prestador_hold_pix_notify(ctx):
    rid = novo_repasse(ctx)
    antes = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=2)
    r = up(ctx, rid, xml("12.50", "39053344705", TOMADOR))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "nf_em_analise" and j["conferencia"] is None
    doc = db.parceiro_repasses.find_one({"repasse_id": rid})
    assert doc.get("transfer_id") is None and doc["status"] == "nf_em_analise"
    assert any("emitiu" in p for p in doc["conferencia"]["problemas"])
    n = db.notifications.count_documents({"title": "NF de indicador para conferir", "created_at": {"$gte": antes}, "body": {"$regex": ctx["code"]}})
    assert n >= 1
    # reupload while in analysis blocked
    r2 = up(ctx, rid, xml("12.50", DOC_IND, TOMADOR))
    assert r2.status_code == 409


def test_wrong_content_type(ctx):
    rid = novo_repasse(ctx)
    r = up(ctx, rid, b"hello", "text/plain", "nf.txt")
    assert r.status_code == 415 and r.json()["detail"]["codigo"] == "RP-03"


# --- Recusar/aprovar: validação, permissões e 409/404
def test_recusar_validation_and_flow(ctx):
    rid = novo_repasse(ctx)
    assert up(ctx, rid, xml("99.00", DOC_IND, TOMADOR)).json()["status"] == "nf_em_analise"
    assert requests.post(f"{B}/admin/parceiros/repasses/{rid}/recusar", headers=ctx["cli"], json={"motivo": "abc"}).status_code in (401, 403)
    assert requests.post(f"{B}/admin/parceiros/repasses/{rid}/aprovar", headers=ctx["cli"]).status_code in (401, 403)
    assert requests.post(f"{B}/admin/parceiros/repasses/{rid}/recusar", headers=ctx["adm"], json={"motivo": "x"}).status_code == 422
    assert requests.post(f"{B}/admin/parceiros/repasses/rp_naoexiste123/recusar", headers=ctx["adm"], json={"motivo": "abcd"}).status_code == 404
    r = requests.post(f"{B}/admin/parceiros/repasses/{rid}/recusar", headers=ctx["adm"], json={"motivo": "  Valor errado na nota  "})
    assert r.status_code == 200 and r.json()["status"] == "aguardando_nf" and r.json()["recusa"] == "Valor errado na nota"
    d = db.parceiro_repasses.find_one({"repasse_id": rid})
    assert len(d["notas_recusadas"]) == 1 and d["nf_em"] is None
    r = requests.post(f"{B}/admin/parceiros/repasses/{rid}/recusar", headers=ctx["adm"], json={"motivo": "outra vez"})
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "RP-07"
    assert requests.post(f"{B}/admin/parceiros/repasses/{rid}/aprovar", headers=ctx["adm"]).status_code == 409
    res = requests.get(f"{B}/parceiro/resumo", headers=ctx["cli"]).json()
    rr = next(x for c in res["codigos"] if c["code"] == ctx["code"] for x in c["repasses"] if x["repasse_id"] == rid)
    assert rr["recusa"] == "Valor errado na nota"


# --- Match em PDF com texto (pypdf) -> PIX tentado
def test_pdf_match_goes_to_pix(ctx):
    rid = novo_repasse(ctx, 37.9)
    r = up(ctx, rid, pdf_nf("37,90", "529.982.247-25", "29.242.165/0001-51"), "application/pdf", "nf.pdf")
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("pago", "sem_pix", "erro_pix"), r.json()
    conf = db.parceiro_repasses.find_one({"repasse_id": rid})["conferencia"]
    assert conf["ok"] and conf["fonte"] == "texto"


# --- Config tomador: validação, permissão, uso na conferência, lista mostra tomador
def test_config_tomador_used(ctx):
    assert requests.put(f"{B}/admin/parceiros/config", headers=ctx["cli"], json={"tomador_cnpj": OUTRO_CNPJ}).status_code in (401, 403)
    r = requests.put(f"{B}/admin/parceiros/config", headers=ctx["adm"], json={"tomador_cnpj": "11.222.333/0001-80"})
    assert r.status_code == 400 and r.json()["detail"]["codigo"] == "RP-08"
    try:
        r = requests.put(f"{B}/admin/parceiros/config", headers=ctx["adm"], json={"tomador_cnpj": OUTRO_CNPJ})
        assert r.status_code == 200 and r.json()["tomador_cnpj"] == "11.222.333/0001-81"
        lst = requests.get(f"{B}/admin/parceiros/repasses", headers=ctx["adm"]).json()
        assert lst["tomador_cnpj"] == "11.222.333/0001-81"
        rid = novo_repasse(ctx)
        r = up(ctx, rid, xml("12.50", DOC_IND, TOMADOR))  # old tomador now mismatch
        assert r.json()["status"] == "nf_em_analise"
        r = requests.post(f"{B}/admin/parceiros/repasses/{rid}/aprovar", headers=ctx["adm"])
        assert r.status_code == 200 and r.json()["status"] in ("pago", "sem_pix", "erro_pix")
        assert db.parceiro_repasses.find_one({"repasse_id": rid}).get("aprovado_por")
    finally:
        assert requests.put(f"{B}/admin/parceiros/config", headers=ctx["adm"], json={"tomador_cnpj": TOMADOR}).status_code == 200
    assert requests.get(f"{B}/admin/parceiros/repasses", headers=ctx["adm"]).json()["tomador_cnpj"] == "29.242.165/0001-51"


# --- Ranking
def test_ranking_fields_and_sort(ctx):
    agora = datetime.datetime.now(datetime.timezone.utc)
    uid = "TEST_u_" + uuid.uuid4().hex[:8]
    ctx["created"]["users"].append(uid)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@example.com", "name": "TEST_Rank", "promo_code": ctx["code"], "promo_em": agora, "created_at": agora})
    for v in (1000.0, 2345.67):
        pid = "pay_TEST_" + uuid.uuid4().hex[:8]
        ctx["created"]["pays"].append(pid)
        db.rateios.insert_one({"payment_id": pid, "code": ctx["code"], "valor": round(v / 10, 2), "bruto": v, "em": agora, "status": "aguardando_nf", "repasse_id": "x"})
    rk = requests.get(f"{B}/admin/parceiros/ranking", headers=ctx["adm"]).json()
    ln = next(x for x in rk["ranking"] if x["code"] == ctx["code"])
    assert ln["novos"] == 1 and ln["clientes"] == 1 and ln["pagamentos"] == 2 and ln["gerado"] == 3345.67 and ln["parte"] == 334.57 and ln["nome"] == "TEST_Ind Rank"
    g = [x["gerado"] for x in rk["ranking"]]
    assert g == sorted(g, reverse=True)
    assert rk["mes"] == datetime.datetime.now().strftime("%Y-%m") or len(rk["mes"]) == 7
    prev = requests.get(f"{B}/admin/parceiros/ranking?mes=2020-01", headers=ctx["adm"]).json()
    assert next(x for x in prev["ranking"] if x["code"] == ctx["code"])["gerado"] == 0
    assert requests.get(f"{B}/admin/parceiros/ranking").status_code == 401


@pytest.mark.parametrize("mes", ["2026-13", "2026-00", "abc"])
def test_ranking_bad_month_no_500(ctx, mes):
    r = requests.get(f"{B}/admin/parceiros/ranking?mes={mes}", headers=ctx["adm"])
    assert r.status_code in (200, 400, 422), f"{mes}: {r.status_code}"
