# Diagnóstico só-leitura do servidor de WhatsApp (ZAP_API_URL). Não imprime a chave.
import asyncio
import os
import sys
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
import core.zap as z  # noqa: E402


async def main():
    print("configurado:", z.configurado())
    b = z._base()
    u = urlparse(b)
    print("host:", u.netloc, "path:", u.path, "key_len:", len(z._env("ZAP_API_KEY")))
    k = z._env("ZAP_API_KEY")
    async with httpx.AsyncClient(timeout=20) as hc:
        for p in ("/health", "/instances"):
            try:
                r = await hc.get(b + p, headers={"x-api-key": k, "apikey": k, "Authorization": f"Bearer {k}"})
                print("GET", p, r.status_code, r.text[:200].replace(k, "***") if k else r.text[:200])
            except Exception as e:
                print("GET", p, "ERRO", type(e).__name__, str(e)[:200])
        root = f"{u.scheme}://{u.netloc}"
        for p in ("/", "/api/health", "/health"):
            try:
                r = await hc.get(root + p)
                print("ROOT GET", p, r.status_code, r.text[:120])
            except Exception as e:
                print("ROOT GET", p, "ERRO", type(e).__name__, str(e)[:200])


asyncio.run(main())
