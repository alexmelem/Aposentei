# Helper: create/delete a TEST_ CPF+PIN user for RevenueCat Test Store purchase flow (iteration 236)
import os, sys, random, requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')


def gen_cpf():
    while True:
        d = [random.randint(0, 9) for _ in range(9)]
        for n in (9, 10):
            d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
        if len(set(d)) > 1:
            return "".join(map(str, d))


if __name__ == "__main__":
    cpf = gen_cpf()
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_RC Comprador", "pin": "1357", "aceite": True})
    print(r.status_code)
    j = r.json()
    print("CPF", cpf, "UID", j.get("user", {}).get("user_id"))
