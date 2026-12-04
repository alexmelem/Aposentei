# Iteração 112: calibração automática da leitura por IA (propor -> quarentena -> aprovar -> leitura IA do escritório)
# Autolimpante: faz backup de bases_calibracao antes e restaura no fim (só os docs que existiam; apaga só os criados aqui).
import io
import os

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OFFICE = "of_a9afc3c07a08"
ABA = "03_protocolo_cnis"
STATE = {"amostras": [], "aprovados": [], "propor": None}


def _login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _cnis_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for ln in ["INSTITUTO NACIONAL DO SEGURO SOCIAL", "CNIS - Cadastro Nacional de Informacoes Sociais - Extrato Previdenciario",
               "NIT: 123.45678.90-1   CPF: ***.***.***-**   Nome: XXXXXXXX", "Data de nascimento: 10/05/1968   Nome da mae: XXXXX",
               "Seq. 1  Codigo Emp. 12.345.678/0001-90  Origem do Vinculo: METALURGICA TESTE LTDA  Data Inicio: 01/03/1990  Data Fim: 31/12/2005",
               "Tipo Filiado no Vinculo: Empregado   Ultima Remuneracao: 12/2005", "Remuneracoes: Competencia 01/1990 Remuneracao 1.200,00",
               "Seq. 2 Origem do Vinculo: COMERCIO EXEMPLO SA Data Inicio: 01/02/2006 Indicadores: PEXT",
               "Legenda: IEAN - exposicao a agente nocivo; PEXT - pendencia de vinculo extemporaneo; AVRC-DEF - acerto"] * 2:
        c.drawString(30, y, ln)
        y -= 18
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def backup():
    docs = list(DB.bases_calibracao.find({}))
    ids = {d["_id"] for d in docs}
    yield docs
    for d in DB.bases_calibracao.find({}, {"_id": 1}):
        if d["_id"] not in ids:
            DB.bases_calibracao.delete_one({"_id": d["_id"]})
    for d in docs:
        DB.bases_calibracao.replace_one({"_id": d["_id"]}, d)
    for a in STATE["amostras"]:
        DB.calibracao_amostras.delete_many({"amostra": a})


@pytest.fixture(scope="module")
def admin():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def client():
    return _login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="module")
def owner():
    return {**_login("test_owner_desat@exemplo.com", "Teste123!"), "X-Office-Id": OFFICE}


class TestCalibPropor:
    def test_sem_auth_401(self):
        r = requests.post(f"{BASE}/api/admin/calibracao/propor", files={"file": ("c.pdf", _cnis_pdf(), "application/pdf")}, data={"documento": "CNIS"}, timeout=30)
        assert r.status_code == 401, r.text

    def test_nao_admin_403(self, client):
        r = requests.post(f"{BASE}/api/admin/calibracao/propor", headers=client, files={"file": ("c.pdf", _cnis_pdf(), "application/pdf")}, data={"documento": "CNIS"}, timeout=30)
        assert r.status_code == 403, r.text

    def test_arquivo_invalido_400(self, admin):
        r = requests.post(f"{BASE}/api/admin/calibracao/propor", headers=admin, files={"file": ("a.txt", b"texto qualquer", "text/plain")}, data={"documento": "CNIS"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "arquivo_invalido", r.text

    def test_documento_invalido_422(self, admin):
        r = requests.post(f"{BASE}/api/admin/calibracao/propor", headers=admin, files={"file": ("c.pdf", _cnis_pdf(), "application/pdf")}, data={"documento": "RG"}, timeout=30)
        assert r.status_code == 422, r.text

    def test_propor_cnis(self, admin):
        r = requests.post(f"{BASE}/api/admin/calibracao/propor", headers=admin, files={"file": ("cnis.pdf", _cnis_pdf(), "application/pdf")}, data={"documento": "CNIS"}, timeout=240)
        assert r.status_code == 200, r.text
        d = r.json()
        print("propor", d)
        STATE["amostras"].append(d["amostra"])
        STATE["propor"] = d
        assert d["pontos"] + d["nao_amostraveis"] == 48  # pontos "amostravel=NAO" não são calibrados por documento
        assert d["propostos"] + d["sem_ancora"] == d["pontos"]
        assert d["propostos"] >= 1
        assert DB.calibracao_amostras.count_documents({"amostra": d["amostra"]}) == d["pontos"]

    def test_propor_nao_mexe_no_aprovado_nem_duplica(self, admin):
        # CN-06 aprovado por usuário real: não pode mudar nem ganhar cópia em quarentena
        docs = list(DB.bases_calibracao.find({"aba": ABA, "codigo": "CN-06"}, {"_id": 0, "status": 1, "aprovado_por": 1}))
        print("CN-06 docs", docs)
        assert any(x["status"] == "aprovado" and x.get("aprovado_por") == "user_7305f0283ab7" for x in docs)
        assert len(docs) == 1, f"duplicado: {docs}"


class TestCalibListAprovar:
    def test_list(self, admin):
        r = requests.get(f"{BASE}/api/admin/calibracao", headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert set(d) == {"03_protocolo_cnis", "04_protocolo_ppp"}
        c = d[ABA]
        assert isinstance(c["propostas"], list) and isinstance(c["sem_casar_3_docs"], list) and c["amostras"] >= 1
        for p in c["propostas"]:
            assert p["status"] in ("quarentena", "aprovado") and "docs" in p and "casou" in p
        mine = [p for p in c["propostas"] if p.get("amostra") == STATE["amostras"][-1] and p["status"] == "quarentena"]
        assert mine, "nenhuma proposta da minha amostra em quarentena"
        STATE["mine"] = [p["codigo"] for p in mine]

    def test_list_nao_admin_403(self, client):
        assert requests.get(f"{BASE}/api/admin/calibracao", headers=client, timeout=30).status_code == 403

    def test_aprovar_aba_invalida_422(self, admin):
        r = requests.post(f"{BASE}/api/admin/calibracao/aprovar", headers=admin, json={"aba": "xx", "codigos": ["CN-01"]}, timeout=30)
        assert r.status_code == 422

    def test_aprovar_lista_vazia_422(self, admin):
        r = requests.post(f"{BASE}/api/admin/calibracao/aprovar", headers=admin, json={"aba": ABA, "codigos": []}, timeout=30)
        assert r.status_code == 422

    def test_leitura_e_aprovar(self, admin, owner):
        pdf = _cnis_pdf()
        r0 = requests.post(f"{BASE}/api/office/leitura/ia", headers=owner, files={"file": ("cnis.pdf", pdf, "application/pdf")}, data={"documento": "CNIS"}, timeout=240)
        assert r0.status_code == 200, r0.text
        before = r0.json()
        print("antes", before["calibracao_pendente"], before["aguardando_calibracao"], list(before["sugestoes"]))
        alvo = [c for c in STATE["mine"] if c != "CN-06"][:4]
        r = requests.post(f"{BASE}/api/admin/calibracao/aprovar", headers=admin, json={"aba": ABA, "codigos": alvo}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["aprovados"] == len(alvo)
        STATE["aprovados"] = alvo
        aprov = {x["codigo"] for x in DB.bases_calibracao.find({"aba": ABA, "status": "aprovado"}, {"codigo": 1})}
        assert set(alvo) <= aprov
        # reaprovar não conta de novo
        assert requests.post(f"{BASE}/api/admin/calibracao/aprovar", headers=admin, json={"aba": ABA, "codigos": alvo}, timeout=30).json()["aprovados"] == 0
        r1 = requests.post(f"{BASE}/api/office/leitura/ia", headers=owner, files={"file": ("cnis.pdf", pdf, "application/pdf")}, data={"documento": "CNIS"}, timeout=240)
        assert r1.status_code == 200, r1.text
        d = r1.json()
        print("depois", d["calibracao_pendente"], d["sugeridos"], d["sugestoes"])
        assert d["aguardando_calibracao"] is False
        assert set(d["sugestoes"]) <= aprov, set(d["sugestoes"]) - aprov
        assert set(alvo) <= set(d["sugestoes"])
        assert d["calibracao_pendente"] == 48 - len(d["sugestoes"])
        assert d["calibracao_pendente"] == before["calibracao_pendente"] - len(alvo)
