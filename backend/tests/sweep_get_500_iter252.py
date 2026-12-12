# Iter252: varredura de GETs sem parâmetro de caminho (cliente, equipe, dono de escritório) procurando 5xx
import os, re, requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + '/api'
SKIP = ("/whatsapp/qr", "/media/", "/web", "/cron", "/export", "/backup", "/office/crm", "/office/whatsapp", "/stream", "/sse", "/download")


def login(path, body):
    r = requests.post(f"{API}{path}", json=body, timeout=30)
    r.raise_for_status()
    return r.json()["session_token"]


toks = {
    "cliente": login("/auth/senha/entrar", {"cpf": "99856982901", "senha": "teste123"}),
    "equipe": login("/auth/login", {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}),
    "dono_esc": login("/auth/login", {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}),
}
src = open('/app/backend/server.py').read()
paths = sorted(set(re.findall(r'^@api\.get\("([^"{]+)"\)', src, re.M)))
paths = [p for p in paths if not any(s in p for s in SKIP)]
bad = []
for who, t in toks.items():
    for p in paths:
        if who != "equipe" and p.startswith("/admin"):
            continue
        try:
            r = requests.get(f"{API}{p}", headers={"Authorization": f"Bearer {t}"}, timeout=40)
            if r.status_code >= 500:
                bad.append((who, p, r.status_code, r.text[:150]))
        except Exception as e:
            bad.append((who, p, "EXC", str(e)[:150]))
print(f"checked {len(paths)} paths x {len(toks)} users")
for b in bad:
    print("5XX:", b)
print("DONE, bad =", len(bad))
