# Iteration 32 in-process: does a 2nd admin_bill_plan re-bill the referral discount? (_asaas_on mocked False; no Asaas calls)
import asyncio, sys, uuid
from unittest import mock
sys.path.insert(0, "/app/backend")
import server  # noqa: E402


class Req:
    headers = {}
    base_url = "http://x/"
    url = type("U", (), {"scheme": "https", "netloc": "x"})()


async def main():
    uid = f"user_test_iter32cb_{uuid.uuid4().hex[:6]}"
    await server.db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "TEST_Iter32 clawback", "referral_credit": 100.0, "created_at": server.now_utc()})
    await server.db.adhesions.insert_one({"adhesion_id": f"adh_{uid}", "user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 1200.0, "installments": 12, "accepted_at": server.now_utc()})
    await server.db.cases.insert_one({"case_id": f"case_{uid}", "user_id": uid, "status": "deferido", "created_at": server.now_utc()})
    try:
        with mock.patch.object(server, "_asaas_on", return_value=False), mock.patch.object(server, "_public_base", return_value="http://x"), \
             mock.patch.object(server, "_emit_bg", return_value=None):
            d1 = await server.admin_bill_plan(uid, Req(), {"email": "t"})
            tot1 = sum(p["value"] for p in d1["payments"])
            print("1st billing: n=", len(d1["payments"]), "total=", tot1, "first=", d1["payments"][0]["value"], d1["payments"][0]["description"])
            try:
                d2 = await server.admin_bill_plan(uid, Req(), {"email": "t"})
                tot2 = sum(p["value"] for p in d2["payments"])
                print("2nd billing ACCEPTED: n=", len(d2["payments"]), "total=", tot2, "-> discount clawed back" if tot2 >= 1200 else "")
            except server.HTTPException as e:
                print("2nd billing blocked:", e.status_code, e.detail)
    finally:
        await server.db.users.delete_one({"user_id": uid})
        await server.db.adhesions.delete_one({"user_id": uid})
        await server.db.cases.delete_one({"user_id": uid})
        await server.db.billings.delete_one({"user_id": uid})
        await server.db.notifications.delete_many({"user_id": uid})
        await server.db.billing_locks.delete_many({"_id": {"$regex": f"^{uid}"}})

asyncio.run(main())
