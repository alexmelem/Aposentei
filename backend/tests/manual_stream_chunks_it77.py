# Manual check: how /api/ai/ask stream chunks arrive (to evaluate per-chunk _no_inss filtering)
import os, requests
BASE = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
tok = requests.post(f"{BASE}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}).json()["session_token"]
h = {"Authorization": f"Bearer {tok}"}
for i in range(2):
    r = requests.post(f"{BASE}/ai/ask", json={"question": "Liste 5 passos curtos para pedir aposentadoria, citando o site Meu INSS em cada passo."}, headers=h, stream=True, timeout=120)
    chunks = [l[6:] for l in r.iter_lines(decode_unicode=True) if l and l.startswith("data: ")]
    print("N chunks:", len(chunks), "sample:", chunks[:12])
    full = "".join(chunks)
    print("Meu Previdência" in full, "INSS count:", full.count("INSS"), "| do Previdência:", "do Previdência" in full)
    print(full[:600])
