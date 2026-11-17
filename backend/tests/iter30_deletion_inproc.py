# Iteration 30 in-process check: _deletion_once purges TEST_ users >7 days without contest; keeps 6-day and contested (send_email mocked).
import asyncio, sys, uuid
from datetime import timedelta
sys.path.insert(0, "/app/backend")
import server  # noqa: E402

SENT = []


async def fake_send_email(*, to, subject, html, force=False):
    SENT.append((to, subject, force))
    return "fake"


server.send_email = fake_send_email


async def main():
    tag = uuid.uuid4().hex[:6]
    now = server.now_utc()
    users = {
        "old": now - timedelta(days=8),
        "recent": now - timedelta(days=6),
        "contested": now - timedelta(days=8),
    }
    ids = {}
    for k, when in users.items():
        uid = f"user_test_iter30_{k}_{tag}"
        ids[k] = uid
        doc = {"user_id": uid, "email": f"test_iter30_{k}_{tag}@example.com", "name": f"TEST_{k}", "created_at": now, "deletion_requested_at": when}
        if k == "contested":
            doc["deletion_contested_at"] = now
            doc["deletion_contest_reason"] = "TEST_pendente"
        await server.db.users.insert_one(doc)
        await server.db.documents.insert_one({"doc_id": f"doc_t30_{k}_{tag}", "user_id": uid, "filename": "TEST.pdf"})
        await server.db.chat_messages.insert_one({"message_id": f"msg_t30_{k}_{tag}", "user_id": uid, "lawyer_id": "lw_ana_silva", "text": "TEST"})
    try:
        await server._deletion_once()
        res = {}
        for k, uid in ids.items():
            res[k] = (await server.db.users.count_documents({"user_id": uid}), await server.db.documents.count_documents({"user_id": uid}),
                      await server.db.chat_messages.count_documents({"user_id": uid}))
        audit = await server.db.audit_log.count_documents({"action": "account_deleted_auto", "user_id": ids["old"]})
        print("remaining (users, docs, msgs):", res)
        print("emails:", SENT, "| audit:", audit)
        ok = (res["old"] == (0, 0, 0) and res["recent"] == (1, 1, 1) and res["contested"] == (1, 1, 1) and audit == 1
              and [s for s in SENT if ids["old"].split("_")[3] in s[0]] == [(f"test_iter30_old_{tag}@example.com", "Sua conta no INSS Fácil foi excluída", True)]
              and len(SENT) == 1)
        print("PASS" if ok else "FAIL")
    finally:
        for uid in ids.values():
            await server._purge_user(uid)
        await server.db.audit_log.delete_many({"user_id": {"$in": list(ids.values())}})

asyncio.run(main())
