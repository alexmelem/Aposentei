"""Simulação: documentos por balão, prazo do INSS (Tema 1066) com aviso, e gestão das empresas (dados só TESTSIM)."""
import asyncio, os, sys
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID, CASO, EMP = "TESTSIM_dm", "case_TESTSIM_dm", "TESTSIM_emp"
AVISOS = []


async def main():
    db = S.db
    S._notify = lambda *a, **k: asyncio.sleep(0, AVISOS.append(a))
    for col, f in (("office_cases", {"office_id": OID}), ("office_agenda", {"office_id": OID}), ("offices", {"office_id": {"$in": [OID, EMP]}}), ("office_members", {"office_id": EMP})):
        await db[col].delete_many(f)
    await db.office_cases.insert_one({"office_id": OID, "case_id": CASO, "title": "Pensão da Maria", "client_id": "c1", "deleted_at": None})
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "user_TESTSIM", "office": {"office_id": OID, "kind": "escritorio"}}
    r = await S.peca_prev_docs(CASO, "pensao_morte", "adm", ctx)
    print("docs pensão", [d["kind"] for d in r["docs"] if d["proprio"]], "| ressalvas", len(r["ressalvas"]))
    assert {"certidao_obito", "prova_uniao", "docs_dependentes"} <= {d["kind"] for d in r["docs"]} and not r["ressalvas"]
    r = await S.peca_prev_docs(CASO, "apos_especial", "jud", ctx)
    assert {"ppp", "ltcat", "carta_inss"} <= {d["kind"] for d in r["docs"]} and len(r["ressalvas"]) == 2
    assert len((await S.peca_prev_docs(CASO, "aux_incapacidade", "jud", ctx))["ressalvas"]) == 3
    # prazo: pedido há 70 dias de pensão (60 dias) -> vencido; aviso uma vez só
    data = S.datetime.now(S.TZ).date() - timedelta(days=70)
    p = await S.caso_protocolo_inss(CASO, S.ProtocoloInssIn(data=data, especie="pensao_morte", numero="123"), ctx)
    ag = await db.office_agenda.find_one({"office_id": OID, "ag_id": p["ag_id"]})
    print("prazo", p["prazo_dias"], p["vence"], "| agenda:", ag["titulo"])
    assert p["prazo_dias"] == 60 and ag and "mandado de segurança" in ag["obs"]
    await S._prazos_inss_vencidos()
    await S._prazos_inss_vencidos()
    meus = [a for a in AVISOS if a[0] == "user_TESTSIM"]
    print("avisos", len(meus), meus[0][1])
    assert len(meus) == 1 and "mandado_seguranca" in meus[0][4]
    # trocar a data remove o compromisso antigo
    p2 = await S.caso_protocolo_inss(CASO, S.ProtocoloInssIn(data=data + timedelta(days=30), especie="pensao_morte"), ctx)
    assert (await db.office_agenda.find_one({"ag_id": p["ag_id"]}))["removido_em"] and p2["ag_id"] != p["ag_id"]
    # gestão das empresas
    await db.offices.insert_one({"office_id": EMP, "name": "Empresa Sim", "kind": "empresa", "created_at": S.now_utc()})
    linha = await S._emp_linha({"office_id": EMP, "name": "Empresa Sim"}, {}, S.datetime.now(S.TZ))
    print("empresa", linha["saude"], linha["motivos"], linha["implantacao_pct"])
    assert linha["risco"] and linha["implantacao_pct"] == 0 and "Sem assinatura" in linha["motivos"]
    await S.admin_empresa_acomp(EMP, S.AdmAcompIn(nota="ligar", proximo_contato=S.datetime.now(S.TZ).date()), {"user_id": "adm", "name": "Equipe"})
    assert (await db.offices.find_one({"office_id": EMP}))["acomp"]["nota"] == "ligar"
    for col, f in (("office_cases", {"office_id": OID}), ("office_agenda", {"office_id": OID}), ("offices", {"office_id": {"$in": [OID, EMP]}})):
        await db[col].delete_many(f)
    print("OK")

asyncio.run(main())
