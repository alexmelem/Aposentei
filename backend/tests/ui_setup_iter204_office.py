"""Iter204 UI: 'up' cria dono TEST_ (CPF + PIN 4821) com um espaço TEST_ próprio; 'down' apaga só o que foi criado aqui."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
import iter169_seed as seed  # noqa: E402
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
F = "/tmp/iter204_office_ui.json"
if sys.argv[1] == "up":
    uid, tok = seed.criar_usuario("TEST_ Iter204 UI Dono")
    r = requests.post(f"{API}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Iter204 UI Espaço"}, headers={"Authorization": f"Bearer {tok}"}, timeout=60)
    oid = r.json()["office_id"]
    cpf = seed.db.users.find_one({"user_id": uid})["cpf"]
    json.dump({"uid": uid, "oid": oid, "cpf": cpf}, open(F, "w")); print("up", uid, oid, cpf)
elif sys.argv[1] == "status":
    st = json.load(open(F)); print(seed.db.offices.find_one({"office_id": st["oid"]}, {"_id": 0, "status": 1, "active": 1, "excluido_em": 1}),
                                   list(seed.db.office_members.find({"office_id": st["oid"]}, {"_id": 0, "status": 1, "role": 1})))
else:
    st = json.load(open(F)); seed.apagar(st["uid"], [st["oid"]]); print("down ok")
