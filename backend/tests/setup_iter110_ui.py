# Iteração 110 (UI): cria 1 usuário TEST escritório (com caso) e 1 usuário TEST empresa (com caso); imprime JSON p/ Playwright
import os, uuid, json, io, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
out = {}
for tag, kind in (("esc", "escritorio"), ("emp", "empresa")):
    email = f"test_i110ui_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST UI {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/api/me/private-ack", headers=h, timeout=30)
    oid = requests.post(f"{BASE}/api/offices", headers=h, json={"name": f"TEST_UI110 {tag}", "kind": kind}, timeout=30).json()["office_id"]
    cid = requests.post(f"{BASE}/api/office/cases", headers={**h, "X-Office-Id": oid}, json={"title": f"TEST_caso UI {tag}"}, timeout=30).json()["case_id"]
    out[tag] = {"email": email, "office_id": oid, "case_id": cid}
# PDF tipo CNIS para o file chooser
from reportlab.pdfgen import canvas
c = canvas.Canvas("/tmp/cnis_i110.pdf")
y = 800
for ln in ["INSTITUTO NACIONAL DO SEGURO SOCIAL - CNIS Extrato Previdenciario", "NIT: 123.45678.90-1  CPF: 529.982.247-25  Nome: MARIA TESTE DA SILVA",
           "Data de nascimento: 10/05/1968  Nome da mae: ANA TESTE", "Seq 1 Empregador 12.345.678/0001-90 METALURGICA TESTE LTDA Empregado 01/03/1990 a 31/12/2005 IEAN",
           "Remuneracoes 01/1990 1.200,00 02/1990 1.200,00", "Seq 2 98.765.432/0001-10 COMERCIO EXEMPLO SA 01/02/2006 sem data fim PEXT PREM-EXT",
           "Contribuinte individual 01/2015 a 12/2018 GPS", "Legenda: IEAN exposicao a agente nocivo; PEXT pendencia de vinculo extemporaneo"]:
    c.drawString(30, y, ln); y -= 18
c.save()
print(json.dumps(out))
