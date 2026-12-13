# Iter 257: (1) lista de pendências 'faltam' por consulta, (2) provas no PDF do tempo especial, (3) leitura por caso (404 caso inválido)
import io
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CRIADAS, CASOS, TES = set(), [], []
TE = "leitura-cnis-ppp"
PER = [{"empresa": "ACME METALURGICA LTDA", "inicio": "01/03/2001", "fim": "31/12/2005", "agente": "ruído", "enquadramento": "código 2.0.1",
        "base_legal": "Decreto 3.048/99", "situacao": "reconhecivel"},
       {"empresa": "BETA QUIMICA SA", "inicio": "02/01/2006", "fim": "30/06/2010", "agente": "benzeno", "enquadramento": "código 1.0.3",
        "base_legal": "Decreto 3.048/99", "situacao": "reconhecivel"}]


def _pdf(paginas) -> bytes:
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for txt in paginas:
        c.drawString(72, 720, txt)
        c.drawString(72, 700, f"TEST_ {uuid.uuid4().hex}")
        c.showPage()
    c.save()
    return buf.getvalue()


def _pages(b: bytes) -> int:
    from pypdf import PdfReader
    return len(PdfReader(io.BytesIO(b)).pages)


def _up(h, slug, case_id, nome, kind="", paginas=None):
    data = {"case_id": case_id or ""}
    if kind:
        data["kind"] = kind
    r = requests.post(f"{API}/office/consultas/servico/{slug}/arquivos", headers=h, data=data,
                      files=[("file", (nome, _pdf(paginas or [nome]), "application/pdf"))], timeout=90)
    if r.ok and r.json().get("consulta_id"):
        CRIADAS.add(r.json()["consulta_id"])
    return r


def _get(h, slug, case_id):
    return requests.get(f"{API}/office/consultas/servico/{slug}", headers=h, params={"case_id": case_id or ""}, timeout=30)


PPP_PAGS = ["PPP - Perfil Profissiografico Previdenciario capa", "ACME METALURGICA LTDA periodo 01/03/2001 a 31/12/2005 ruido 92 dB",
            "BETA QUIMICA SA periodo 02/01/2006 a 30/06/2010 benzeno"]
CTPS_PAGS = ["Carteira de Trabalho - identificacao", "Contrato ACME METALURGICA LTDA admissao 01/03/2001 saida 31/12/2005",
             "Contrato BETA QUIMICA SA admissao 02/01/2006 saida 30/06/2010"]


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"owner login {r.status_code}")
    t = r.json()
    return {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}


@pytest.fixture(scope="module")
def casos(owner):
    out = []
    for n in ("X", "Y", "Z"):
        r = requests.post(f"{API}/office/cases", headers=owner, json={"title": f"TEST_ caso iter257 {n}"}, timeout=30)
        assert r.status_code == 200, r.text[:200]
        out.append(r.json()["case_id"])
    CASOS.extend(out)
    return out


@pytest.fixture(scope="module", autouse=True)
def limpeza(owner):
    yield
    for t in TES:
        db.tempo_especial.delete_one({"te_id": t})
    for cid in CRIADAS:
        db.consultas.update_one({"consulta_id": cid}, {"$unset": {"te_id": ""}})
        requests.post(f"{API}/office/consultas/{cid}/concluir", headers=owner, timeout=30)
    for c in CASOS:
        db.office_cases.delete_one({"case_id": c, "title": {"$regex": "^TEST_ caso iter257"}})


# (1) Pendências: faltam 2 -> 1 -> 0 por kind
class TestFaltam:
    def test_faltam_2_1_0(self, owner, casos):
        x = casos[0]
        assert _up(owner, TE, x, "TEST_doc_a.pdf", "cnis", PPP_PAGS[:1]).status_code == 200
        f1 = _get(owner, TE, x).json().get("faltam")
        print("apos cnis:", f1)
        assert f1 == ["Carteira de Trabalho", "PPP de cada empresa"], f1
        lst = requests.get(f"{API}/office/consultas", headers=owner, timeout=30).json()
        it = next((i for i in lst if i.get("case_id") == x and i["slug"] == TE), None)
        assert it and it.get("faltam") == f1, it
        assert _up(owner, TE, x, "TEST_doc_b.pdf", "ctps", CTPS_PAGS).status_code == 200
        f2 = _get(owner, TE, x).json().get("faltam")
        assert f2 == ["PPP de cada empresa"], f2
        assert _up(owner, TE, x, "TEST_doc_c.pdf", "ppp", PPP_PAGS).status_code == 200
        f3 = _get(owner, TE, x).json().get("faltam")
        assert f3 == [], f3
        lst = requests.get(f"{API}/office/consultas", headers=owner, timeout=30).json()
        it = next((i for i in lst if i.get("case_id") == x and i["slug"] == TE), None)
        assert it and it.get("faltam") == [], it

    def test_faltam_pelo_nome(self, owner, casos):
        y = casos[1]
        assert _up(owner, TE, y, "TEST_ppp_acme.pdf", "", PPP_PAGS).status_code == 200
        assert _up(owner, TE, y, "TEST_carteira_acme.pdf", "", CTPS_PAGS).status_code == 200
        f = _get(owner, TE, y).json().get("faltam")
        assert f == ["CNIS com remunerações"], f

    def test_faltam_leitura_cnis_kind_minusculo(self, owner, casos):
        """Leitura do CNIS: arquivo enviado com kind=cnis e nome neutro deveria contar como CNIS."""
        r = _up(owner, "leitura-cnis", casos[2], "TEST_extrato_previdenciario.pdf", "cnis")
        print("leitura-cnis upload:", r.status_code, r.text[:150])
        if r.status_code != 200:
            pytest.skip("slug leitura-cnis não aceita upload por /arquivos")
        f = _get(owner, "leitura-cnis", casos[2]).json().get("faltam")
        print("leitura-cnis faltam:", f)
        assert f == [], f"enviado CNIS (kind=cnis, nome 'extrato') e ainda falta: {f}"

    def test_faltam_leitura_ppp(self, owner, casos):
        r = _up(owner, "leitura-ppp", casos[2], "TEST_ppp_empresa.pdf", "ppp")
        print("leitura-ppp upload:", r.status_code, r.text[:150])
        if r.status_code != 200:
            pytest.skip("slug leitura-ppp não aceita upload por /arquivos")
        f = _get(owner, "leitura-ppp", casos[2]).json().get("faltam")
        print("leitura-ppp faltam:", f)
        assert f == [], f"enviado PPP (kind=ppp, nome 'ppp') e ainda falta: {f}"

    def test_cliente_consultas_tem_faltam(self):
        t = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
        if t.status_code != 200:
            pytest.skip(f"cliente login {t.status_code}")
        j = t.json()
        h = {"Authorization": f"Bearer {j.get('session_token') or j.get('token')}"}
        r = requests.get(f"{API}/consultas", headers=h, timeout=30)
        assert r.status_code == 200
        lst = r.json()
        print("cliente consultas:", [(i["slug"], i.get("faltam")) for i in lst][:6])
        assert isinstance(lst, list)
        assert all(isinstance(i.get("faltam"), list) for i in lst)


# (2) Provas no PDF do tempo especial
class TestProvasTE:
    def _te(self, office_id, user_id, status="pronto"):
        te = f"te_TEST{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        db.tempo_especial.insert_one({"te_id": te, "office_id": office_id, "user_id": user_id, "status": status, "criado_em": now,
                                      "documentos": {"ppp": 1, "ctps": 1},
                                      "resultado": {"segurado": "TEST_ Segurado", "conclusao": {"possibilidade": "alta", "fundamento": "TEST_"},
                                                    "periodos": PER} if status == "pronto" else None})
        TES.append(te)
        return te

    def test_pdf_tem_anexo(self, owner, casos):
        c = _get(owner, TE, casos[0]).json()
        assert c.get("consulta_id"), "consulta do caso X ausente (rode TestFaltam antes)"
        base_te = self._te(c["office_id"], c["user_id"])
        rb = requests.get(f"{API}/office/tempo-especial/{base_te}/pdf", headers=owner, timeout=120)
        assert rb.status_code == 200 and rb.content[:4] == b"%PDF", rb.text[:200]
        base = _pages(rb.content)
        te = self._te(c["office_id"], c["user_id"])
        db.consultas.update_one({"consulta_id": c["consulta_id"]}, {"$set": {"te_id": te}})
        r = requests.get(f"{API}/office/tempo-especial/{te}/pdf", headers=owner, timeout=180)
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        n = _pages(r.content)
        print("paginas base:", base, "com provas:", n)
        assert n == base + 1 + 4, f"esperado base+capa+4 folhas, veio {n} (base {base})"

    def test_pdf_kind_pelo_nome(self, owner, casos):
        c = _get(owner, TE, casos[1]).json()
        assert c.get("consulta_id")
        te = self._te(c["office_id"], c["user_id"])
        db.consultas.update_one({"consulta_id": c["consulta_id"]}, {"$set": {"te_id": te}})
        base_te = self._te(c["office_id"], c["user_id"])
        base = _pages(requests.get(f"{API}/office/tempo-especial/{base_te}/pdf", headers=owner, timeout=120).content)
        r = requests.get(f"{API}/office/tempo-especial/{te}/pdf", headers=owner, timeout=180)
        n = _pages(r.content)
        print("kind pelo nome: base", base, "com provas", n)
        assert n == base + 5

    def test_processando_409(self, owner, casos):
        c = _get(owner, TE, casos[0]).json()
        te = self._te(c["office_id"], c["user_id"], "processando")
        r = requests.get(f"{API}/office/tempo-especial/{te}/pdf", headers=owner, timeout=60)
        assert r.status_code == 409, r.status_code

    def test_pdf_de_outro_escritorio_404(self, owner, casos):
        c = _get(owner, TE, casos[0]).json()
        te = self._te("of_TESToutro", c["user_id"])
        r = requests.get(f"{API}/office/tempo-especial/{te}/pdf", headers=owner, timeout=60)
        assert r.status_code == 404


# (3) Leitura por caso: caso inválido -> 404 antes da IA
class TestLeituraCaso:
    def test_leitura_ia_caso_invalido(self, owner):
        r = requests.post(f"{API}/office/leitura/ia", headers=owner, data={"documento": "CNIS", "case_id": "case_naoexiste257"},
                          files=[("file", ("TEST_cnis.pdf", _pdf(["CNIS"]), "application/pdf"))], timeout=60)
        print("leitura ia caso inválido:", r.status_code, r.text[:150])
        assert r.status_code == 404
