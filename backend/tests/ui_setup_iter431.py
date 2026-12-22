# iter431 UI setup: cria cliente/caso TEST_ no espaço Jurídico demo com períodos; `clean` apaga só o que foi criado
import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30).json()
H = {"Authorization": f"Bearer {r['session_token']}"}
if sys.argv[1:] == ["setup"]:
    requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30)
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i431ui Carlos"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i431ui Aposentadoria"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1960-05-10", "sexo": "M",
                 "deficiencia_alvo": "", "periodos": [{"pid": "u1", "inicio": "1985-01-01", "fim": "2005-12-31", "empresa": "TEST Metal Ltda", "tipo": "comum"},
                                                      {"pid": "u2", "inicio": "2006-01-01", "fim": "2022-12-31", "empresa": "TEST Beta SA", "tipo": "comum"}]})
    itens = [{"sid": f"s{i}", "competencia": f"{(i % 12) + 1:02d}/{2000 + i // 12}", "valor": 3000 + i, "empresa": "TEST Beta SA", "origem": "manual"} for i in range(60)]
    requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"itens": itens, "regra": "ec103"})
    out = {"token": r["session_token"], "cli": cli, "caso": cid}
    json.dump(out, open("/tmp/iter431.json", "w"))
    print(out)
else:
    d = json.load(open("/tmp/iter431.json"))
    print(requests.delete(f"{API}/office/cases/{d['caso']}", headers=H, timeout=30).status_code,
          requests.delete(f"{API}/office/clients/{d['cli']}", headers=H, timeout=30).status_code)
