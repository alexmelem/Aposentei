# Iteration 27 in-process helper: runs _late_warning_once with Asaas disabled and send_email captured (no real e-mail).
# usage: python iter27_inproc.py late
import asyncio, json, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: E402

server._asaas_on = lambda: False
SENT = []


async def _capture(*a, **k):
    SENT.append({"to": k.get("to"), "subject": k.get("subject"), "html": k.get("html")})

server.send_email = _capture


async def main():
    if sys.argv[1] == "late":
        await server._late_warning_once()
    print("RESULT" + json.dumps({"sent": SENT}, default=str))

asyncio.run(main())
