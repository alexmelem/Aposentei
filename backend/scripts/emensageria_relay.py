"""Repasse do eSocial (eMensageria) para rodar na VPS no Brasil.
Só leva o pedido a app.emensageria.com.br; não guarda nem registra token ou conteúdo.
Rodar:  EMENSAGERIA_RELAY_TOKEN="senha-longa" venv/bin/uvicorn emensageria_relay:app --host 127.0.0.1 --port 8090
No nginx:  location /em/ { proxy_pass http://127.0.0.1:8090; proxy_set_header Host $host; client_max_body_size 10m; }
           location /djen/ { proxy_pass http://127.0.0.1:8090; proxy_set_header Host $host; }
DJEN também responde em /em/djen/... (funciona só com a linha /em/ do nginx; basta trocar este arquivo e reiniciar).
"""
import hmac
import os

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response

EM = "https://app.emensageria.com.br"
CNJ = "https://comunicaapi.pje.jus.br"  # DJEN: só consulta pública de comunicações (GET)
TOKEN = os.environ.get("EMENSAGERIA_RELAY_TOKEN") or ""
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/em/saude")
async def saude():
    return {"ok": True}


@app.api_route("/em/{caminho:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def repasse(caminho: str, request: Request, x_relay_token: str = Header("")):
    if caminho == "djen/saude":
        return {"ok": True, "djen": True}
    if caminho.startswith("djen/"):
        return await djen(caminho[5:], request, x_relay_token)  # DJEN pelo mesmo caminho /em/ do nginx
    if not TOKEN or not hmac.compare_digest(x_relay_token, TOKEN):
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


@app.get("/djen/saude")
async def djen_saude():
    return {"ok": True, "versao": 3}  # versão 3: segue o 308 do CNJ e pede JSON (sem User-Agent de navegador)


@app.get("/djen/{caminho:path}")
async def djen(caminho: str, request: Request, x_relay_token: str = Header("")):
    """Repasse do DJEN (CNJ): só GET em /api/v1/comunicacao, sem guardar nada."""
    if not TOKEN or not hmac.compare_digest(x_relay_token, TOKEN):
        raise HTTPException(status_code=401, detail="token")
    if not caminho.startswith("api/v1/comunicacao") or ".." in caminho:
        raise HTTPException(status_code=400, detail="caminho")
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, max_redirects=3) as c:  # o CNJ às vezes responde 308; segue só dentro do CNJ
        # sem "Mozilla" no User-Agent: com ele o CNJ manda para a página do navegador PJe (HTML) em vez do JSON
        r = await c.get(f"{CNJ}/{caminho}", params=dict(request.query_params), headers={"Accept": "application/json", "User-Agent": "AposenteiDJEN/1.0 (+https://aposenteiapp.com.br)"})
    if not str(r.url).startswith(CNJ):
        raise HTTPException(status_code=502, detail="redirecionamento_fora_do_cnj")
    return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"))
