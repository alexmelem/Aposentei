# iter442 UI setup: login demo, ativa escritório, adiciona 3 salários TEST_ abaixo do mínimo (complementação); "clean" remove
import json, os, sys, requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + '/api'
r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30)
tok = r.json()['session_token']; H = {"Authorization": f"Bearer {tok}"}
requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30)
SAL = f"{API}/casos/cs_demo_escritorio/salarios"
itens = [x for x in requests.get(SAL, headers=H, timeout=60).json().get("itens") or [] if not str(x.get("sid", "")).startswith("TEST_")]
if sys.argv[1:] == ["setup"]:
    itens += [{"sid": f"TEST_c{i}", "competencia": f"{m:02d}/2021", "valor": 500.0, "origem": "manual"} for i, m in enumerate((3, 4, 5))]
print(requests.put(SAL, headers=H, json={"itens": itens}, timeout=120).status_code, len(itens))
json.dump({"token": tok}, open("/tmp/iter442.json", "w"))
