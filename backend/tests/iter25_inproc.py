# Iteration 25 in-process helper: runs server logic with Asaas DISABLED (monkeypatched) so no real charges are created.
# usage: python iter25_inproc.py multa <user_id> | accelerate
import asyncio, json, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: E402
from starlette.requests import Request  # noqa: E402

server._asaas_on = lambda: False


async def _noop(*a, **k):
    return None

server.send_email = _noop


async def main():
    mode = sys.argv[1]
    if mode == "multa":
        uid = sys.argv[2]
        req = Request({"type": "http", "headers": [(b"host", b"test.example")], "method": "POST", "path": "/"})
        d = await server.request_rescission(server.RescissionIn(confirm=True, motivo="TEST_motivo"), req, user={"user_id": uid})
        d.pop("created_at", None)
        print("RESULT" + json.dumps(d, default=str))
    elif mode == "accelerate":
        await server._accelerate_once()
        await server._accelerate_once()
        print("RESULT" + json.dumps({"ok": True}))

asyncio.run(main())
