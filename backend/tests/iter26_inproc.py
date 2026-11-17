# Iteration 26 in-process helper: Asaas DISABLED (monkeypatched) — simulates failures of _make_charge / races.
# usage: python iter26_inproc.py accel_fail | multa_fail <uid> | dup <uid> | cobrar_deferido <uid>
import asyncio, json, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from starlette.requests import Request  # noqa: E402

server._asaas_on = lambda: False


async def _noop(*a, **k):
    return None

server.send_email = _noop
REQ = Request({"type": "http", "headers": [(b"host", b"test.example")], "method": "POST", "path": "/"})


async def _boom(*a, **k):
    raise RuntimeError("TEST_simulated_asaas_failure")


async def main():
    mode = sys.argv[1]
    out = {}
    if mode == "accel_fail":
        orig = server._make_charge
        server._make_charge = _boom
        await server._accelerate_once()
        server._make_charge = orig
        out = {"ok": True}
    elif mode == "accel_ok":
        await server._accelerate_once()
        out = {"ok": True}
    elif mode == "multa_fail":
        server._make_charge = _boom
        try:
            await server.request_rescission(server.RescissionIn(confirm=True, motivo="TEST_fail"), REQ, user={"user_id": sys.argv[2]})
            out = {"status": 200}
        except HTTPException as e:
            out = {"status": e.status_code, "detail": e.detail}
    elif mode == "dup":
        uid = sys.argv[2]
        orig_q = server._rescission_quote

        async def racing_quote(user_id):
            q = await orig_q(user_id)
            # simula outra requisição concorrente que gravou a rescisão primeiro
            await server.db.rescissions.insert_one({"rescission_id": "res_TESTwinner", "user_id": user_id, "fine": 0, "pct": 0, "payment_id": None})
            return q
        server._rescission_quote = racing_quote
        d = await server.request_rescission(server.RescissionIn(confirm=True), REQ, user={"user_id": uid})
        out = {"rescission_id": d.get("rescission_id"), "count": await server.db.rescissions.count_documents({"user_id": uid})}
    elif mode == "cobrar_deferido":
        try:
            d = await server.admin_bill_plan(sys.argv[2], REQ, admin={"user_id": "TEST_admin", "role": "admin"})
            out = {"status": 200, "keys": list(d.keys()) if isinstance(d, dict) else str(type(d))}
        except HTTPException as e:
            out = {"status": e.status_code, "detail": e.detail}
    print("RESULT" + json.dumps(out, default=str))

asyncio.run(main())
