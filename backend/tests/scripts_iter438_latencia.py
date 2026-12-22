# iter438: mede se a geração da peça (job) / cálculo de atrasados bloqueia o event loop (latência de /api/auth/senha/entrar em paralelo)
import os
import sys
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30)
H = {"Authorization": f"Bearer {r.json()['session_token']}"}
requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30)
caso = sys.argv[1]
stop = False


def ping():
    while not stop:
        t = time.time()
        try:
            requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=60)
        except Exception as e:  # noqa: BLE001
            print("ping erro", e)
        dt = time.time() - t
        if dt > 3:
            print(f"LENTO {dt:.1f}s @ {time.strftime('%H:%M:%S')}")
        time.sleep(1)


th = threading.Thread(target=ping, daemon=True)
th.start()
BASE = {"der": "2019-03-10", "ate": "2026-12-31", "rmi": 2000, "citacao": "2020-06-01", "honorarios_pct": 10, "sentenca": "2025-06-30"}
for i in range(3):
    t = time.time()
    a = requests.post(f"{API}/casos/{caso}/atrasados", headers=H, json=BASE, timeout=120)
    print("atrasados", a.status_code, f"{time.time()-t:.1f}s")
t = time.time()
l = requests.post(f"{API}/casos/{caso}/atrasados/relatorio-link", headers=H, json=BASE, timeout=120)
pdf = requests.get(API.rsplit('/api', 1)[0] + l.json()["url"], timeout=120)
print("pdf", pdf.status_code, f"{time.time()-t:.1f}s")
if len(sys.argv) > 2:
    j = requests.post(f"{API}/office/cases/{caso}/pecas/job", headers=H, json={"slug": "peca-judicial-previdenciaria", "relato": "TEST_ aposentadoria por idade negada na DER 10/03/2019."}, timeout=60).json()
    print("job", j)
    for _ in range(30):
        time.sleep(5)
        s = requests.get(f"{API}/pecas/job/{j['job_id']}", headers=H, timeout=60).json()
        if s.get("estado") != "gerando":
            print("estado", s.get("estado"), s.get("peca_id"))
            if s.get("peca_id"):
                t = time.time()
                f = requests.get(f"{API}/office/pecas/{s['peca_id']}/arquivo", params={"formato": "pdf"}, headers=H, timeout=120)
                print("arquivo", f.status_code, f"{time.time()-t:.1f}s")
            break
stop = True
time.sleep(2)
