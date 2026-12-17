# Iter327: zera documentos/periodos/salarios do consumidor TEST_ (só o usuário TEST criado) e grava o /me para injetar no localStorage
import json, os, sys, requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
S = json.load(open("/tmp/ui_iter327.json"))
who = sys.argv[1] if len(sys.argv) > 1 else "cons"
if who == "cons":
    uid = S["cons"]["user_id"]
    print(db.documents.delete_many({"user_id": uid}).deleted_count, db.casos_periodos.delete_many({"chave": f"u:{uid}"}).deleted_count, db.casos_salarios.delete_many({"chave": f"u:{uid}"}).deleted_count)
elif who == "esc":
    oid = S["esc"]["office_id"]
    for c in ("office_client_docs", "office_client_cnis"):
        print(c, db[c].delete_many({"office_id": oid}).deleted_count)
    for c in ("casos_periodos", "casos_salarios"):
        print(c, db[c].delete_many({"chave": f"o:{oid}"}).deleted_count)
for k in ("cons", "esc", "apoio", "cont"):
    S[k]["me"] = requests.get(f"{B}/auth/me", headers={"Authorization": f"Bearer {S[k]['token']}"}).json()
json.dump(S, open("/tmp/ui_iter327.json", "w"))
print({k: (S[k]["me"].get("email"), S[k]["me"].get("perfil_inicial")) for k in ("cons", "esc", "apoio", "cont")})
