"""Iter406: aviso real de meta estourada (notificação do dono TEST_ + dedupe via cobranca_avisos), só no escritório de /tmp/iter336.json."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

ST = json.load(open("/tmp/iter336.json"))
OID, UID = ST["owner"]["office_id"], ST["owner"]["user_id"]


async def main():
    db = S.db
    idx = await db.cobranca_avisos.index_information()
    print("indices cobranca_avisos:", {k: v.get("unique") for k, v in idx.items()})
    hoje = S.datetime.now(S.TZ).date()
    await db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc_TEST406av", "tipo": "pagar", "descricao": "Aluguel", "valor": 800.0, "categoria": "aluguel",
                                     "pago_em": hoje.isoformat(), "removido_em": None, "vencimento": hoje.isoformat()})
    await db.gasto_metas.update_one({"office_id": OID}, {"$set": {"office_id": OID, "outras": 500.0, "impostos": 10000.0}}, upsert=True)
    antes = await db.notifications.count_documents({"user_id": UID})
    await S._gasto_metas_avisos(OID)
    await S._gasto_metas_avisos(OID)
    ns = await db.notifications.find({"user_id": UID, "created_at": {"$exists": True}}, {"_id": 0}).sort("created_at", -1).to_list(5)
    novos = await db.notifications.count_documents({"user_id": UID}) - antes
    key = f"{OID}:meta:outras:{hoje.strftime('%Y-%m')}"
    av = await db.cobranca_avisos.find_one({"key": key})
    print("novas notificações:", novos, "| aviso key:", bool(av), "| ultima:", ns[0]["title"], "-", ns[0]["body"], ns[0].get("url"))
    assert novos == 1 and av and ns[0]["title"] == "Outras despesas passou da meta do mês" and ns[0]["url"] == "/gastos"
    assert not await db.cobranca_avisos.find_one({"key": f"{OID}:meta:impostos:{hoje.strftime('%Y-%m')}"})
    # cleanup só o que foi criado
    await db.notifications.delete_many({"user_id": UID, "title": "Outras despesas passou da meta do mês"})
    await db.cobranca_avisos.delete_many({"office_id": OID, "etapa": "meta_gasto"})
    await db.gasto_metas.delete_many({"office_id": OID})
    await db.gestao_lanc.delete_many({"office_id": OID, "lanc_id": "lc_TEST406av"})
    print("OK")

asyncio.run(main())
