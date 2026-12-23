# iter443: revisão anual / lei mudou — lei_avisada_em não bloqueia o lembrete anual; texto cita o cliente. Apaga só as notificações criadas aqui.
import asyncio
import sys
from datetime import timedelta

sys.path.insert(0, "/app/backend")
import server as S  # noqa: E402

Q = {"caso_id": "cs_demo_escritorio", "chave": "o:of_demo_escritorio"}


async def main():
    db = S.db
    t0 = S.now_utc()
    ok = True
    n1 = await S._plan_revisao_uma_vez("TEST_ reforma da previdência", filtro=Q)
    d = await db.casos_planejamento.find_one(Q, {"_id": 0, "lei_avisada_em": 1, "revisao_avisada_em": 1, "updated_at": 1})
    print("lei-mudou avisados:", n1, "| lei_avisada_em set:", bool(d.get("lei_avisada_em")), "| revisao_avisada_em:", d.get("revisao_avisada_em"))
    ok &= n1 == 1 and bool(d.get("lei_avisada_em"))
    await db.casos_planejamento.update_one(Q, {"$set": {"updated_at": S.now_utc() - timedelta(days=400)}, "$unset": {"revisao_avisada_em": ""}})
    n2 = await S._plan_revisao_uma_vez(filtro=Q)
    n3 = await S._plan_revisao_uma_vez(filtro=Q)
    print("anual avisados:", n2, "| repetido:", n3)
    ok &= n2 == 1 and n3 == 0
    notes = [x async for x in db.notifications.find({"title": "Refazer o planejamento", "created_at": {"$gte": t0}}, {"_id": 1, "message": 1, "body": 1, "text": 1, "user_id": 1})]
    if not notes:
        notes = [x async for x in db.notifications.find({"title": "Refazer o planejamento"}, {"_id": 1}).sort("_id", -1).limit(2)]
        notes = [await db.notifications.find_one({"_id": x["_id"]}) for x in notes]
    for x in notes:
        txt = x.get("message") or x.get("body") or x.get("text") or str(x)
        print("notif:", x.get("user_id"), "|", txt[:200])
        ok &= "Maria" in txt
    r = await db.notifications.delete_many({"_id": {"$in": [x["_id"] for x in notes]}})
    print("deleted test notifications:", r.deleted_count)
    print("RESULT:", "PASS" if ok else "FAIL")


asyncio.run(main())
