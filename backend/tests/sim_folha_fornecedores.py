"""Simulação: pagamento automático da folha e pagamento de fornecedor (Asaas falso; dados só TESTSIM)."""
import asyncio, os, sys
from datetime import datetime as _dt
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID, EMP = "TESTSIM_fp", "emp_TESTSIM_fp"
TR = []


async def fake(method, path, key, body=None, params=None, base=None):
    if path == "/finance/balance":
        return {"balance": 5000.0}
    if path in ("/transfers", "/bill"):
        TR.append((path, body))
        return {"id": f"tr_{len(TR)}", "status": "PENDING"}
    raise AssertionError(path)


class Dez(_dt):
    @classmethod
    def now(cls, tz=None):
        return _dt(2026, 12, 7, 11, 0, tzinfo=tz)


async def main():
    db = S.db
    S._baas, S._baas_key = fake, (lambda c: "k")
    S._baas_avisar_donos = lambda *a: asyncio.sleep(0)
    MAIL, WA = [], []
    async def mail(**k): MAIL.append(k); return "id"
    async def wa(oid, fone, texto, *a, **k): WA.append((fone, texto)); return True
    S.send_email, S._wa_mandar = mail, wa
    cols = ("baas_contas", "folha_empresas", "folha_competencias", "folha_funcionarios", "folha_pagamentos", "fornecedores", "forn_pagamentos", "gestao_lanc", "baas_previas", "baas_transacoes", "folha_links")
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    await db.baas_contas.insert_one({"office_id": OID, "enc": b"x", "status": "APPROVED"})
    await db.folha_empresas.insert_one({"office_id": OID, "empresa_id": EMP, "razao": "Empresa TESTSIM", "pagamento_auto": {"ativo": True, "dia": 5}})
    await db.folha_funcionarios.insert_many([{"office_id": OID, "empresa_id": EMP, "func_id": "f1", "pix_tipo": "CPF", "pix_chave": "52998224725", "email": "delivered@resend.dev", "telefone": "11988887777"},
                                             {"office_id": OID, "empresa_id": EMP, "func_id": "f2"}])
    await db.folha_competencias.insert_one({"office_id": OID, "empresa_id": EMP, "competencia": "2026-11", "status": "fechada",
                                            "resultado": {"linhas": [{"func_id": "f1", "nome": "Ana", "liquido": 2100.5}, {"func_id": "f2", "nome": "Beto", "liquido": 1800}]}})
    S.datetime = Dez
    try:
        await S._folha_pagar_auto()
        await S._folha_pagar_auto()
    finally:
        S.datetime = _dt
    ps = await db.folha_pagamentos.find({"office_id": OID}, {"_id": 0}).to_list(10)
    print("folha", sorted((p["nome"], p["status"]) for p in ps), "| pix:", [t[1]["value"] for t in TR])
    assert [t[1]["value"] for t in TR] == [2100.5] and {p["status"] for p in ps} == {"enviado", "sem_pix"}
    cc = next(p for p in ps if p["status"] == "enviado")["contracheque"]
    print("contracheque", cc, len(MAIL), len(WA))
    assert cc == {"email": True, "whatsapp": True} and "/api/folha/doc/" in WA[0][1]
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "user_TESTSIM", "office": {"office_id": OID, "name": "Escritório TESTSIM"}}
    f = await S.forn_criar(S.FornecedorIn(nome="Papelaria", pix_tipo="CNPJ", pix_chave="11222333000181", email="delivered@resend.dev", produtos=[{"nome": "Papel", "valor": 35.9}]), ctx)
    p = await S.forn_pag_novo(f["forn_id"], S.FornPagIn(descricao="Papel", valor=35.9, vencimento="2026-12-20", recorrente=True), ctx)
    pv = await S.forn_pag_previa(p["pag_id"], ctx)
    r = await S.forn_pag_pagar(p["pag_id"], S.BaasConfirmaIn(codigo=pv["codigo"]), ctx)
    print("fornecedor", r, TR[-1][1]["value"])
    assert r["proximo"] == "2027-01-20" and TR[-1][1]["value"] == 35.9 and r["comprovante_enviado"] and "Comprovante" in MAIL[-1]["subject"]
    tok = r["comprovante_url"].rsplit("/", 1)[1]
    pdf = await S.forn_comprovante_pdf(tok)
    assert pdf.body[:4] == b"%PDF"
    lst = await S.forn_listar(ctx)
    assert lst["pagos"][0]["enviado"] and lst["pagos"][0]["comprovante_url"]
    try:
        await S.forn_comprovante_reenviar(p["pag_id"], ctx); raise SystemExit("sem limite")
    except S.HTTPException as e:
        assert e.status_code == 429
    S._barreira_funcao("/api/office/clients", ["agenda"])
    for rota in ("/api/folha/empresas", "/api/office/fornecedores"):
        try:
            S._barreira_funcao(rota, ["agenda"]); raise SystemExit("liberou")
        except S.HTTPException as e:
            assert e.status_code == 403 and e.detail["codigo"] == "PF-01"
    S._barreira_funcao("/api/folha/empresas", None); S._barreira_funcao("/api/folha/empresas", ["folha"])
    print("funcoes ok, comprovante ok")
    try:
        await S.forn_pag_pagar(p["pag_id"], S.BaasConfirmaIn(codigo=pv["codigo"]), ctx)
        raise SystemExit("pagou 2x")
    except S.HTTPException as e:
        assert e.status_code == 410
    lc = await db.gestao_lanc.find({"office_id": OID, "origem": "fornecedor"}).to_list(5)
    assert len(lc) == 2 and sum(1 for x in lc if x["pago_em"]) == 1
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
