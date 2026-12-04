"""UI setup iter123: pedidos isentos do admin (sem Asaas) para ver os serviços liberados. `cleanup` apaga só pelos pedido_id gravados."""
import json, os, sys
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB, SLUGS
ARQ = "/tmp/it123_ped.json"
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    ids = json.load(open(ARQ))
    for pid in ids:
        DB.servico_pedidos.delete_one({"pedido_id": pid})
    print("removidos", len(ids))
else:
    t = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30).json()["session_token"]
    h = {"Authorization": f"Bearer {t}"}
    ids = []
    for s in SLUGS[1:]:
        r = requests.post(f"{BASE}/servicos/{s}/pedido", json={"forma": "PIX", "periodicidade": "mensal"}, headers=h, timeout=30)
        print(s, r.status_code, r.json().get("status"), r.json().get("isento"))
        if r.status_code == 200:
            ids.append(r.json()["pedido_id"])
        p = requests.get(f"{BASE}/servicos/{s}/pagina", headers=h, timeout=30).json()
        print("   pagina liberado=", p.get("liberado"), "pronto=", p.get("pronto"))
    json.dump(ids, open(ARQ, "w"))
