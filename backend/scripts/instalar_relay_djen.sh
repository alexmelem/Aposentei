#!/usr/bin/env bash
# Instala o repasse do DJEN numa VPS no Brasil (Ubuntu/Debian). Rode como root:  bash instalar_relay_djen.sh
set -euo pipefail
apt-get update -y && apt-get install -y python3 python3-venv openssl curl
mkdir -p /opt/djen-relay && cd /opt/djen-relay
cat > djen_relay.py <<'PY'
import hmac, os
import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
CNJ = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"
TOKEN = os.environ["DJEN_RELAY_TOKEN"]
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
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
PY
python3 -m venv venv && ./venv/bin/pip install -q fastapi uvicorn httpx
if [ ! -f /etc/djen-relay.env ]; then echo "DJEN_RELAY_TOKEN=$(openssl rand -hex 24)" > /etc/djen-relay.env; chmod 600 /etc/djen-relay.env; fi
cat > /etc/systemd/system/djen-relay.service <<'UNIT'
[Unit]
Description=Repasse DJEN (Aposentei)
After=network.target
[Service]
EnvironmentFile=/etc/djen-relay.env
WorkingDirectory=/opt/djen-relay
ExecStart=/opt/djen-relay/venv/bin/uvicorn djen_relay:app --host 0.0.0.0 --port 8080
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable --now djen-relay
command -v ufw >/dev/null && ufw allow 8080/tcp || true
sleep 2
curl -s http://127.0.0.1:8080/saude && echo
echo "Teste do CNJ a partir desta VPS (espera 200):"
curl -s -o /dev/null -w "%{http_code}\n" "https://comunicaapi.pje.jus.br/api/v1/comunicacao?numeroOab=1&ufOab=SP"
echo "Senha do repasse (copie para o cartão seguro do app, campo DJEN_RELAY_TOKEN):"
cut -d= -f2 /etc/djen-relay.env
