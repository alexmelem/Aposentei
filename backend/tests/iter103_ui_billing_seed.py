"""Iteration 103 UI seed: TEST owner with paid order (plano+IA+pacote) and pacote refund, to check invoice rendering in BillingCard. --cleanup=<email> removes it."""
import sys
sys.path.insert(0, "/app/backend/tests")
import requests  # noqa: E402
import test_iteration103_billing_conflict_http as T  # noqa: E402

B = T.BASE
if len(sys.argv) > 1 and sys.argv[1].startswith("--cleanup="):
    email = sys.argv[1].split("=", 1)[1]
    u = T.DB.users.find_one({"email": email}, {"_id": 0, "user_id": 1})
    for m in T.DB.office_members.find({"user_id": u["user_id"], "role": "proprietario"}, {"_id": 0, "office_id": 1}):
        oid = m["office_id"]
        for c in ("credit_grants", "consumos", "invoice_lines", "billing_orders", "subscriptions", "office_members", "offices", "office_ai_history"):
            T.DB[c].delete_many({"office_id": oid})
        print("cleaned", oid)
    T.DB.users.delete_one({"email": email})
    sys.exit(0)
email, h = T._signup("ui")
oid = requests.post(f"{B}/offices", json={"name": "TEST It103 UI", "kind": "escritorio"}, headers=h).json()["office_id"]
requests.post(f"{B}/me/private-ack", headers=h)
hh = {**h, "X-Office-Id": oid}
requests.get(f"{B}/office/billing", headers=hh)
o = requests.post(f"{B}/office/billing/orders", json={"plano": "escritorio", "ia": True, "pacote_creditos": 10}, headers=hh).json()
adm = T._login("equipe@inssfacil.com", "EquipeINSS2026")
print("paid", requests.post(f"{B}/admin/billing/orders/{o['order_id']}/paid", headers=adm).status_code)
b = requests.get(f"{B}/office/billing", headers=hh).json()
g = next(x["grant_id"] for x in b["saldo"]["concessoes"] if x["tipo"] == "pacote")
print("refund", requests.post(f"{B}/office/billing/refunds", json={"motivo": "desistencia", "grant_id": g}, headers=hh).json().get("valor"))
print("EMAIL", email)
