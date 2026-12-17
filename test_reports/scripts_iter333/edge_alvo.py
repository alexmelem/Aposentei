# Iter333: bordas do alvo (re-marcar dispara de novo? regra 'já cumpre'; e-mail padrão do cliente do escritório)
import json, os, requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/ui_iter327.json"))
H = {"Authorization": f"Bearer {ST['cons']['token']}"}
HE = {"Authorization": f"Bearer {ST['esc']['token']}", "X-Office-Id": ST["esc"]["office_id"]}
UID, EUID = ST["cons"]["user_id"], ST["esc"]["user_id"]
T = "Aposentadoria se aproximando"
db.notifications.delete_many({"user_id": UID, "title": T})
b = {"cenario": "parar", "regra": "Aposentadoria por idade", "email": "TEST_alvo@exemplo.com"}
for i in range(2):
    r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H, json=b, timeout=90)
    print("put", i, r.status_code, r.json()["alvo"]["avisado_em"], "notifs:", db.notifications.count_documents({"user_id": UID, "title": T}))
r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H, json={"cenario": "parar", "regra": "Idade mínima progressiva"}, timeout=90)
print("ja cumpre", r.status_code, r.json()["alvo"])
n = db.notifications.find_one({"user_id": UID, "title": T}, sort=[("created_at", -1)])
print("body:", n["body"])
requests.delete(f"{API}/casos/meu-caso/planejamento/alvo", headers=H, timeout=60)
# escritório: e-mail padrão do cliente
print("client doc:", db.office_clients.find_one({"client_id": ST["esc"]["client_id"]}, {"_id": 0, "contact": 1, "email": 1, "phone": 1}))
c = ST["esc"]["case_id"]
PER = {"modo": "periodos", "nascimento": "1962-02-17", "sexo": "M", "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_E", "tipo": "comum"}]}
print("per esc", requests.put(f"{API}/casos/{c}/periodos", headers=HE, json=PER, timeout=60).status_code)
r = requests.put(f"{API}/casos/{c}/planejamento/alvo", headers=HE, json={"cenario": "parar", "regra": "Regra dos pontos"}, timeout=90)
print("esc alvo", r.status_code, r.json().get("alvo"))
requests.delete(f"{API}/casos/{c}/planejamento/alvo", headers=HE, timeout=60)
