"""Repasse do DJEN para rodar num servidor com IP no Brasil (VPS, Hostinger etc.).
Só repassa GET /api/v1/comunicacao (consulta pública do CNJ) para quem enviar o cabeçalho X-Relay-Token certo.

Como rodar na VPS (Python 3.10+):
    pip install fastapi uvicorn httpx
    export DJEN_RELAY_TOKEN="uma-senha-longa-e-secreta"
    uvicorn djen_relay:app --host 0.0.0.0 --port 8080
Coloque HTTPS na frente (Caddy ou Nginx + Let's Encrypt) e informe no app:
    DJEN_RELAY_URL = https://seu-dominio-na-vps   e   DJEN_RELAY_TOKEN = a mesma senha.
"""
import hmac
import os

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response

CNJ = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"
TOKEN = os.environ["DJEN_RELAY_TOKEN"]
app = FastAPI()


@app.get("/api/v1/comunicacao")
async def comunicacao(request: Request, x_relay_token: str = Header("")):
    if not hmac.compare_digest(x_relay_token, TOKEN):
        raise HTTPException(status_code=401, detail="token")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(CNJ, params=dict(request.query_params), headers={"Accept": "application/json"})
    return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"))


@app.get("/saude")
async def saude():
    return {"ok": True}
