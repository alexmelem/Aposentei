# Iter331: cada atalho do catálogo unificado (catalogoUnificado.ts) tem página /espaco/servico/<slug>/pagina no perfil (sem 404)
import json
import os
import re

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
d = json.load(open("/tmp/ui_iter327.json"))
src = open("/app/frontend/src/catalogoUnificado.ts").read()
atalhos = re.findall(r'slug: "([^"]+)".*?perfis: \[([^\]]+)\](.*?)\}', src)
KIND = {"escritorio": "esc", "contabil": "cont", "empresa": "emp"}
ok = fail = 0
for slug, perfis, resto in atalhos:
    if "rota:" in resto:
        continue
    for p in re.findall(r'"(\w+)"', perfis):
        if p not in KIND:
            continue
        a = d[KIND[p]]
        r = requests.get(f"{API}/espaco/servico/{slug}/pagina", headers={"Authorization": f"Bearer {a['token']}", "X-Office-Id": a["office_id"]}, timeout=30)
        good = r.status_code == 200 and (r.json().get("trava") or {}).get("codigo") != "servico_desconhecido"
        ok += good
        fail += not good
        print(("OK  " if good else "FAIL"), p, slug, r.status_code, "" if good else r.text[:150])
print("ok", ok, "fail", fail)
