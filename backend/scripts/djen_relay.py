"""Repasse do DJEN para rodar num servidor com IP no Brasil (VPS, Hostinger etc.).
Só repassa GET /api/v1/comunicacao (consulta pública do CNJ) para quem enviar o cabeçalho X-Relay-Token certo.

Como rodar na VPS (Python 3.10+):
    pip install fastapi uvicorn httpx
    export DJEN_RELAY_TOKEN="uma-senha-longa-e-secreta"
    uvicorn djen_relay:app --host 0.0.0.0 --port 8080
Para o eSocial (eMensageria) pelo mesmo repasse, defina também na VPS:
    export EMENSAGERIA_RELAY_TOKEN="outra-senha-longa"
e no app: EMENSAGERIA_RELAY_URL = https://seu-dominio-na-vps   e   EMENSAGERIA_RELAY_TOKEN = a mesma senha.
O repasse /em só leva o pedido a app.emensageria.com.br, sem guardar nem registrar o token ou o conteúdo.
Coloque HTTPS na frente (Caddy ou Nginx + Let's Encrypt) e informe no app:
    DJEN_RELAY_URL = https://seu-dominio-na-vps   e   DJEN_RELAY_TOKEN = a mesma senha.
"""
import hmac
import os

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response

CNJ = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"
TOKEN = os.environ.get("DJEN_RELAY_TOKEN") or ""
EM = "https://app.emensageria.com.br"
EM_TOKEN = os.environ.get("EMENSAGERIA_RELAY_TOKEN") or ""
app = FastAPI()


@app.get("/api/v1/comunicacao")
async def comunicacao(request: Request, x_relay_token: str = Header("")):
    if not TOKEN or not hmac.compare_digest(x_relay_token, TOKEN):
        raise HTTPException(status_code=401, detail="token")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(CNJ, params=dict(request.query_params), headers={"Accept": "application/json"})
    return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"))


@app.get("/saude")
async def saude():
    return {"ok": True}


@app.api_route("/em/{caminho:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def emensageria(caminho: str, request: Request, x_relay_token: str = Header("")):
    """Repasse do eSocial: só para a eMensageria, sem seguir redirecionamento; leva só Authorization, Content-Type e Accept."""
    if not EM_TOKEN or not hmac.compare_digest(x_relay_token, EM_TOKEN):
        raise HTTPException(status_code=401, detail="token")
    if ".." in caminho or caminho.startswith("/"):
        raise HTTPException(status_code=400, detail="caminho")
    h = {"User-Agent": "Mozilla/5.0", "Accept": request.headers.get("accept", "application/json")}
    for k in ("authorization", "content-type"):
        if request.headers.get(k):
            h[k] = request.headers[k]
    async with httpx.AsyncClient(timeout=60, follow_redirects=False) as c:
        r = await c.request(request.method, f"{EM}/{caminho}", params=dict(request.query_params), content=await request.body(), headers=h)
    return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"))
