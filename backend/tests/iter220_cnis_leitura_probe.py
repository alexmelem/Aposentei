# Iter220 probe: leitura IA do CNIS sintético preenche tempo_2019_anos e tempo_1998_anos no requerimento de benefício (gasta 1 leitura do cliente teste).
import io, os, json, requests
from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")


def pdf(lines):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=A4); y = 810
    for l in lines:
        if y < 30:
            c.showPage(); y = 810
        c.setFont("Helvetica", 7); c.drawString(20, y, l); y -= 9
    c.save(); return b.getvalue()


def meses(m0, a0, m1, a1):
    m, a = m0, a0
    while (a, m) <= (a1, m1):
        yield f"{m:02d}/{a}"
        m += 1
        if m > 12:
            m, a = 1, a + 1


L = ["INSS - CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS", "Extrato Previdenciario",
     "Nome: TEST JOAO DA SILVA   NIT: 123.45678.90-1   CPF: 000.000.000-00", "Data de nascimento: 10/05/1966   Sexo: Masculino", "",
     "Seq 1  Empregador: ALFA INDUSTRIA LTDA  CNPJ 11.111.111/0001-11  Data Inicio: 01/01/1990  Data Fim: 31/12/2000", "Remuneracoes:"]
L += [f"   Competencia {c}  Remuneracao 2.000,00" for c in meses(7, 1994, 12, 2000)]
L += ["", "Seq 2  Empregador: BETA COMERCIO LTDA  CNPJ 22.222.222/0001-22  Data Inicio: 01/01/2001  Data Fim: (sem data fim)  Ult. Remun.: 11/2026", "Remuneracoes:"]
L += [f"   Competencia {c}  Remuneracao 3.000,00" for c in meses(1, 2001, 11, 2026)]

s = requests.Session()
tok = s.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}).json()["session_token"]
s.headers["Authorization"] = f"Bearer {tok}"
r = s.post(f"{BASE_URL}/api/motores/requerimento-beneficio/ler", files=[("arquivos", ("cnis_test.pdf", pdf(L), "application/pdf"))], timeout=180)
print(r.status_code)
j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"raw": r.text[:300]}
print(json.dumps(j.get("dados", j), ensure_ascii=False)[:800])
print("ESPERADO: tempo_anos~36.9, tempo_2019_anos~29.9, tempo_1998_anos~9.0 (01/01/1990-16/12/1998)")
