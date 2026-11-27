# Helper (iter93): executa uma rodada de _session_reminders_once() do server.py (mesma lógica do loop de 5 min).
import asyncio
import os
import sys

sys.path.insert(0, "/app/backend")
os.chdir("/app/backend")
import server  # noqa: E402

asyncio.run(server._session_reminders_once())
print("ok")
