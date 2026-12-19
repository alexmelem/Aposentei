"""Simulação: arquivos do WhatsApp na pasta do cliente, portal do funcionário, agenda de pagamentos e funções personalizadas (dados só TESTSIM)."""
import asyncio, base64, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402
from core import zap as Z  # noqa: E402

OID, EMP = "TESTSIM_wa", "emp_TESTSIM_wa"
PDF = b"%PDF-1.4 teste"
GUARDADOS = {}


def put(path, data, ct):
    GUARDADOS[path] = data
    return {"path": path}


async def main():
    db = S.db
    S._put_object_sync = put
    cols = ("office_clients", "office_client_docs", "office_wa_arquivos", "office_wa_conversas", "folha_empresas", "folha_competencias", "folha_funcionarios",
            "folha_pagamentos", "forn_pagamentos", "office_members")
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    await db.offices.delete_many({"office_id": OID})
    # 1) WhatsApp -> pasta
    await db.office_clients.insert_one({"office_id": OID, "client_id": "cl_TESTSIM", "name": "Cliente Teste", "contact": "(11) 98888-7777"})
    ev = Z.ler_evento({"event": "messages.upsert", "data": {"key": {"remoteJid": "5511988887777@s.whatsapp.net", "id": "m1"}, "message": {
        "documentMessage": {"mimetype": "application/pdf", "fileName": "contrato.pdf"}, "base64": base64.b64encode(PDF).decode()}}})
    assert ev["midia"]["nome"] == "contrato.pdf" and ev["midia"]["base64"]
    await S._wa_arquivo(OID, "5511988887777", {"client_id": None}, ev)
    d = await db.office_client_docs.find_one({"office_id": OID, "client_id": "cl_TESTSIM"}, {"_id": 0})
    assert d and d["kind"] == "whatsapp" and d["filename"] == "contrato.pdf"
    cv = await db.office_wa_conversas.find_one({"office_id": OID})
    # número desconhecido: fica guardado até o vínculo
    ev2 = Z.ler_evento({"event": "messages.upsert", "data": {"key": {"remoteJid": "5521977776666@s.whatsapp.net", "id": "m2"}, "message": {"imageMessage": {"mimetype": "image/jpeg"}}}})
    async def midia(nome, raw): return {"base64": base64.b64encode(b"\xff\xd8\xff" + b"0" * 10).decode(), "mimetype": "image/jpeg"}
    Z.midia = midia
    await S._wa_arquivo(OID, "5521977776666", {"client_id": None}, ev2)
    assert await db.office_wa_arquivos.count_documents({"office_id": OID, "movido_em": None}) == 1
    await S._wa_arquivos_para_pasta(OID, "5521977776666", "cl_TESTSIM")
    assert await db.office_client_docs.count_documents({"office_id": OID, "client_id": "cl_TESTSIM", "kind": "whatsapp"}) == 2
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "u_TESTSIM", "office": {"office_id": OID, "name": "TESTSIM"}, "areas": None}
    await S.ficha_doc_tipo("cl_TESTSIM", d["doc_id"], S.DocTipoIn(kind="procuracao"), ctx)
    assert (await db.office_client_docs.find_one({"doc_id": d["doc_id"]}))["kind"] == "procuracao"
    print("whatsapp ok", cv is None)
    # 2) funções personalizadas
    await db.offices.insert_one({"office_id": OID, "name": "TESTSIM", "kind": "contabil", "active": True, "created_at": S.now_utc()})
    await db.office_members.insert_one({"office_id": OID, "email": "rec@testsim.com", "role": "advogado", "status": "ativo"})
    fc = await S.funcao_custom_criar(S.FuncaoCustomIn(nome="Recepção", papel="apoio", areas=["agenda", "whatsapp"]), ctx)
    ctx["office"] = await db.offices.find_one({"office_id": OID}, {"_id": 0})
    await S.membro_funcao("rec@testsim.com", S.MembroFuncaoIn(funcao_id=fc["id"]), ctx)
    m = await db.office_members.find_one({"office_id": OID, "email": "rec@testsim.com"})
    assert m["role"] == "apoio" and S._areas_do_membro(ctx["office"], m) == ["agenda", "whatsapp"]
    try:
        S._barreira_funcao("/api/office/crm/x", S._areas_do_membro(ctx["office"], m)); raise SystemExit("liberou")
    except S.HTTPException as e:
        assert e.status_code == 403
    S._barreira_funcao("/api/office/agenda-pagamentos", ["financeiro"])
    await S.funcao_custom_remover(fc["id"], ctx)
    assert "funcao_id" not in await db.office_members.find_one({"office_id": OID, "email": "rec@testsim.com"})
    print("funcoes ok")
    # 3) portal do funcionário + agenda
    await db.folha_empresas.insert_one({"office_id": OID, "empresa_id": EMP, "razao": "Empresa TESTSIM", "pagamento_auto": {"ativo": True, "dia": 5}})
    await db.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": EMP, "func_id": "fTS", "nome": "Ana", "cpf": "529.982.247-25", "admissao": "2024-02-01", "salario": 3000, "ativo": True})
    await db.folha_competencias.insert_one({"office_id": OID, "empresa_id": EMP, "competencia": "2026-11", "status": "fechada", "resultado": S._fp.calcular_folha(
        {"razao": "Empresa TESTSIM", "regime": "simples"}, [await db.folha_funcionarios.find_one({"func_id": "fTS"}, {"_id": 0})], {}, "2026-11")})
    p = await S.portal_funcionario({"user_id": "u", "cpf": "52998224725"})
    v = p["vinculos"][0]
    assert v["empresa"] == "Empresa TESTSIM" and v["contracheques"][0]["competencia"] == "2026-11" and v["informes"] == [2026]
    r = await S.portal_contracheque("fTS", "2026-11", {"cpf": "52998224725"})
    assert r.body[:4] == b"%PDF"
    try:
        await S.portal_contracheque("fTS", "2026-11", {"cpf": "11144477735"}); raise SystemExit("vazou")
    except S.HTTPException as e:
        assert e.status_code == 404
    await db.forn_pagamentos.insert_one({"office_id": OID, "pag_id": "fp_TS", "fornecedor": "Papelaria", "descricao": "Papel", "valor": 50.0, "vencimento": "2026-12-20", "status": "pendente", "forma": "PIX"})
    ag = await S.agenda_pagamentos("2026-12", {**ctx, "role": "proprietario"})
    tipos = {x["tipo"]: x for x in ag["itens"]}
    assert tipos["salarios"]["data"] == "2026-12-05" and tipos["salarios"]["status"] == "automatico" and tipos["fornecedor"]["valor"] == 50.0
    print("portal ok, agenda", ag["a_sair"])
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    await db.offices.delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
