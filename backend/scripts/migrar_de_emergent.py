"""Copia todos os dados do app publicado na Emergent para o servidor próprio (VPS/Dokploy).

Rodar NO SERVIDOR NOVO (dentro do container do backend, pasta /app), com o banco novo já configurado:
    ORIGEM_URL=https://inss-facil-1.emergentagent.host \
    ORIGEM_EMAIL=<ADMIN_EMAIL da origem> ORIGEM_SENHA=<ADMIN_PASSWORD da origem> \
    python scripts/migrar_de_emergent.py

- Lê as coleções pela API de migração da origem (só o administrador principal tem acesso).
- Grava no banco de DATABASE_URL com upsert por _id: pode rodar de novo sem duplicar.
- Baixa os arquivos enviados (documentos, PDFs, imagens) para STORAGE_DIR (modo local).
Use MIGRAR_ARQUIVOS=0 para copiar só o banco.
"""
import os
import sys
from pathlib import Path

import requests
from bson import json_util
from pymongo import MongoClient, ReplaceOne

ORIGEM = (os.environ.get("ORIGEM_URL") or "").rstrip("/")
EMAIL, SENHA = os.environ.get("ORIGEM_EMAIL") or "", os.environ.get("ORIGEM_SENHA") or ""
DESTINO = os.environ.get("DATABASE_URL") or os.environ.get("MONGO_URL") or ""
STORAGE_DIR = Path(os.environ.get("STORAGE_DIR") or "/data/uploads")
PREFIXO = "inss-facil/"
if not (ORIGEM and EMAIL and SENHA and DESTINO):
    sys.exit("Defina ORIGEM_URL, ORIGEM_EMAIL, ORIGEM_SENHA e DATABASE_URL.")

cli = MongoClient(DESTINO)
try:
    db = cli.get_default_database()
except Exception:
    db = cli[os.environ.get("DB_NAME") or "aposentei"]

s = requests.Session()
r = s.post(f"{ORIGEM}/api/auth/login", json={"email": EMAIL, "password": SENHA}, timeout=60)
r.raise_for_status()
s.headers["Authorization"] = f"Bearer {r.json()['session_token']}"

caminhos: set = set()


def _achar_caminhos(v):
    if isinstance(v, str):
        if v.startswith(PREFIXO) and len(v) < 400:
            caminhos.add(v)
    elif isinstance(v, dict):
        for x in v.values():
            _achar_caminhos(x)
    elif isinstance(v, list):
        for x in v:
            _achar_caminhos(x)


cols = s.get(f"{ORIGEM}/api/admin/migracao/colecoes", timeout=120).json()["colecoes"]
print(f"{len(cols)} coleções na origem -> banco de destino '{db.name}'")
for c in cols:
    nome, depois, total = c["nome"], "", 0
    while True:
        r = s.get(f"{ORIGEM}/api/admin/migracao/dados", params={"colecao": nome, "depois": depois, "limite": 500}, timeout=300)
        r.raise_for_status()
        pg = json_util.loads(r.text)
        docs = pg["docs"]
        if not docs:
            break
        db[nome].bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs], ordered=False)
        for d in docs:
            _achar_caminhos(d)
        total += len(docs)
        depois = json_util.dumps(pg["ultimo"], json_options=json_util.CANONICAL_JSON_OPTIONS)
    print(f"  {nome}: {total}")

if os.environ.get("MIGRAR_ARQUIVOS", "1") != "0":
    ok = falha = 0
    for p in sorted(caminhos):
        alvo = (STORAGE_DIR / p).resolve()
        if alvo.exists():
            ok += 1
            continue
        r = s.get(f"{ORIGEM}/api/admin/migracao/arquivo", params={"path": p}, timeout=300)
        if r.status_code != 200:
            falha += 1
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(r.content)
        alvo.with_name(alvo.name + ".ctype").write_text(r.headers.get("content-type") or "application/octet-stream")
        ok += 1
    print(f"arquivos: {ok} copiados, {falha} não encontrados na origem")
print("migração concluída")
