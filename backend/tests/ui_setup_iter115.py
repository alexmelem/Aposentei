"""UI setup iter115: cria um pedido isento do admin num serviço e um estorno de consumo parcial (em_analise) para testar /admin/estornos. Uso: python ui_setup_iter115.py [cleanup ids...]"""
import os
import sys
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    for x in sys.argv[2:]:
        print(x, DB.servico_pedidos.delete_one({"pedido_id": x}).deleted_count, DB.estornos.delete_one({"estorno_id": x}).deleted_count,
              DB.transferencias.delete_one({"transf_id": x}).deleted_count)
    sys.exit(0)
h = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]}
for slug in ("simulacao-beneficio", "leitura-cnis-ppp", "revisao-beneficio"):
    r = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=h)
    if r.status_code == 200:
        p = r.json()
        e = requests.post(f"{BASE}/estornos", json={"pedido_id": p["pedido_id"], "gatilho": "consumo_parcial", "coberto": 10, "lido": 3}, headers=h).json()
        print("PEDIDO", p["pedido_id"], slug, "ESTORNO", e.get("estorno_id"), e.get("estado"))
        break
    print(slug, r.status_code, r.text[:120])
