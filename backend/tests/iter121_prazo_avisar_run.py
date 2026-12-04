"""Helper (iter121): executa _prazos_avisar do servidor duas vezes (idempotência por marco)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402


async def main():
    await server._prazos_avisar()
    await server._prazos_avisar()


asyncio.run(main())
print("ok")
