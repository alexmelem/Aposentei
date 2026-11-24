# Iter 69 UI setup: prints doctor/patient tokens and the run1 order ids (by status key) created by test_iteration69_med_chat_fixes.py
import json
import requests

API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/") + "/api"
st = json.load(open("/tmp/iter69_state_run1.json"))
keys = ["pago", "agendado", "laudo_assinando", "laudo_enviado", "medico_pago", "expirado", "reembolsado_nomsg", "reembolsado_msg"]
out = {"orders": dict(zip(keys, st["orders"]))}
out["doc"] = requests.post(f"{API}/auth/login", json={"email": "medico@aposentei.com", "password": "Medico2026"}).json()["session_token"]
out["p"] = requests.post(f"{API}/auth/login", json={"email": st["patient_email"], "password": "Teste123!"}).json()["session_token"]
json.dump(out, open("/tmp/iter69_ui.json", "w"))
print(json.dumps(out, indent=1))
