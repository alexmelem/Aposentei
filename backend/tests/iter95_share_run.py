# Helper: roda _drive_share_client(user_id) do server.py (mesma lógica do _drive_share_once do loop de lembretes).
import asyncio
import sys

sys.path.insert(0, "/app/backend")
import server  # noqa: E402

asyncio.run(server._drive_share_client(sys.argv[1]))
print("ok")
