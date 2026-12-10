# Helper (iter 237): create TEST_ CPF+PIN user + onboarding (consumidor) for RevenueCat Test Store purchase flow
import os, sys, json, requests
sys.path.insert(0, os.path.dirname(__file__))
from helpers_rc_test_user import BASE_URL, gen_cpf

if __name__ == "__main__":
    cpf = gen_cpf()
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_RC Comprador237", "pin": "1357", "aceite": True})
    j = r.json()
    tok = j.get("token") or j.get("session_token") or j.get("access_token")
    uid = j.get("user", {}).get("user_id")
    h = {"Authorization": f"Bearer {tok}"}
    out = {"status": r.status_code, "cpf": cpf, "uid": uid, "token": tok, "keys": list(j.keys())}
    for path, body in [("/api/me/private-ack", {}), ("/api/me/perfil-inicial", {"perfil": "consumidor"}), ("/api/me/consentimento-ia", {"aceito": True})]:
        rr = requests.post(f"{BASE_URL}{path}", json=body, headers=h)
        out[path] = rr.status_code
    print(json.dumps(out))
