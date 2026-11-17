# Iteration 29 in-process check: send_email skips users with deletion_requested_at (httpx mocked, no real e-mail).
import asyncio, sys, uuid
sys.path.insert(0, "/app/backend")
import server  # noqa: E402

CALLS = []


class _FakeClient:
    def __init__(self, *a, **k): pass
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    async def post(self, *a, **k):
        CALLS.append(k.get("json", {}).get("to"))
        class R:
            status_code = 200
            def json(self): return {"id": "fake"}
        return R()


server.httpx.AsyncClient = _FakeClient


async def main():
    uid = f"user_test_iter29_{uuid.uuid4().hex[:6]}"
    email = f"test_iter29_inproc_{uuid.uuid4().hex[:6]}@example.com"
    await server.db.users.insert_one({"user_id": uid, "email": email, "name": "TEST_inproc", "created_at": server.now_utc()})
    try:
        r1 = await server.send_email(to=email, subject="Teste", html="<p>oi</p>")
        await server.db.users.update_one({"user_id": uid}, {"$set": {"deletion_requested_at": server.now_utc()}})
        r2 = await server.send_email(to=email.upper(), subject="Teste", html="<p>oi</p>")
        print("active result:", r1, "| deleted result:", r2, "| http calls:", CALLS)
        print("PASS" if len(CALLS) == 1 and r2 is None else "FAIL")
    finally:
        await server.db.users.delete_one({"user_id": uid})

asyncio.run(main())
