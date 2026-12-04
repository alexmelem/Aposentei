"""Iteration 120: Peças guiadas por IA (cliente e escritório), recibos no Drive (pagamento isento/estorno não quebram)."""
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
CLIENT = ("teste@inssfacil.com", "teste123")
OWNER = ("test_owner_desat@exemplo.com", "Teste123!")
CASE = "cs_06b71c845d90"
C = {"pecas": [], "pedidos": [], "estornos": [], "consumo_keys": []}
S = {}
AI_TIMEOUT = 180


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


@pytest.fixture(scope="module")
def admin():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def client():
    return login(*CLIENT)


@pytest.fixture(scope="module")
def owner():
    return login(*OWNER)


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for p in C["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    for e in C["estornos"]:
        DB.estornos.delete_one({"estorno_id": e})
    for p in C["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for k in C["consumo_keys"]:
        DB.consumos.delete_one({"key": k})


# ---- Peças do cliente
class TestPecasCliente:
    def test_slug_sem_peca_422(self, admin):
        r = requests.post(f"{BASE}/pecas", json={"slug": "relatorio-caso"}, headers=admin, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "servico_sem_peca", r.text

    def test_cliente_sem_pedido_pago_402(self, client):
        r = requests.post(f"{BASE}/pecas", json={"slug": "revisao-beneficio"}, headers=client, timeout=60)
        assert r.status_code == 402 and r.json()["detail"] == "servico_nao_pago", r.text

    def test_admin_isento_gera_recurso(self, admin):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Pedi aposentadoria em 2024 e o INSS negou por falta de tempo de contribuição."},
                          headers=admin, timeout=AI_TIMEOUT)
        if r.status_code == 422 and "G2" in r.text:
            pytest.skip("G2: admin sem CNIS e carta do INSS (documento obrigatório bloqueia antes de gerar)")
        assert r.status_code == 200, r.text
        d = r.json()
        C["pecas"].append(d["peca_id"])
        S["peca"] = d
        assert d["tipo"] == "recurso" and d["slug"] == "recurso-negativa" and d["office_id"] is None
        assert isinstance(d["titulo"], str) and d["titulo"]
        assert isinstance(d["secoes"], list) and len(d["secoes"]) >= 5
        assert all(s["titulo"] and isinstance(s["paragrafos"], list) for s in d["secoes"])
        assert "_id" not in d and "fatos" not in d
        assert d["aviso"].startswith("Minuta montada")
        txt = str(d["secoes"])
        import re
        for x in re.findall(r"\[A PREENCHER:?([^\]]*)\]", txt):
            x = x.strip() or "dado faltante"
            assert any(x in p for p in d["pendencias"]), f"pendência ausente: {x}"
        print("secoes:", [s["titulo"] for s in d["secoes"]], "pend:", len(d["pendencias"]))

    def test_lista_tem_peca(self, admin):
        if "peca" not in S:
            pytest.skip("sem peça")
        r = requests.get(f"{BASE}/pecas", headers=admin, timeout=30)
        assert r.status_code == 200
        ids = [p["peca_id"] for p in r.json()]
        assert S["peca"]["peca_id"] in ids and all("fatos" not in p for p in r.json())

    def test_arquivo_pdf_docx(self, admin):
        if "peca" not in S:
            pytest.skip("sem peça")
        pid = S["peca"]["peca_id"]
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf", headers=admin, timeout=60)
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=docx", headers=admin, timeout=60)
        assert r.status_code == 200 and "wordprocessingml" in r.headers["content-type"] and r.content[:2] == b"PK"
        tok = admin["Authorization"].split(" ")[1]
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf&token={tok}", timeout=60)  # link do botão Abrir PDF
        assert r.status_code == 200 and r.content[:4] == b"%PDF"

    def test_outra_conta_404(self, client, owner):
        if "peca" not in S:
            pytest.skip("sem peça")
        pid = S["peca"]["peca_id"]
        assert requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf", headers=client, timeout=30).status_code == 404
        assert requests.get(f"{BASE}/office/pecas/{pid}/arquivo?formato=pdf", headers=owner, timeout=30).status_code == 404
        assert pid not in [p["peca_id"] for p in requests.get(f"{BASE}/pecas", headers=client, timeout=30).json()]


# ---- Peças do escritório
class TestPecasEscritorio:
    def test_sem_consumo_402(self, owner):
        r = requests.post(f"{BASE}/office/cases/{CASE}/pecas", json={"slug": "recurso-indeferimento", "relato": "x" * 50}, headers=owner, timeout=60)
        assert r.status_code == 402 and r.json()["detail"] == "servico_nao_consumido", r.text

    def test_slug_sem_peca_422(self, owner):
        r = requests.post(f"{BASE}/office/cases/{CASE}/pecas", json={"slug": "relatorio-caso"}, headers=owner, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "servico_sem_peca"

    def test_caso_alheio_404(self, owner):
        r = requests.post(f"{BASE}/office/cases/cs_inexistente_{RUN}/pecas", json={"slug": "recurso-indeferimento"}, headers=owner, timeout=30)
        assert r.status_code in (403, 404), r.text

    def test_relato_curto_com_consumo_plantado(self, owner):
        # consumo plantado (0 crédito real) para não gastar saldo; removido no teardown pela chave
        oid = DB.office_members.find_one({"email": OWNER[0]}, {"_id": 0, "office_id": 1})["office_id"]
        key = f"svc:TEST_it120_{RUN}"
        DB.consumos.insert_one({"office_id": oid, "key": key, "servico": "recurso-indeferimento", "status": "debitado", "creditos": 0,
                                "at": datetime.now(timezone.utc), "teste": True})
        C["consumo_keys"].append(key)
        r = requests.post(f"{BASE}/office/cases/{CASE}/pecas", json={"slug": "recurso-indeferimento", "relato": "curto demais"}, headers=owner, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "relato_curto", r.text

    def test_gera_peca_escritorio(self, owner):
        if not C["consumo_keys"]:
            pytest.skip("sem consumo")
        rel = "TEST_ Cliente pediu aposentadoria por idade em março de 2025; o INSS indeferiu alegando carência insuficiente de 180 meses."
        r = requests.post(f"{BASE}/office/cases/{CASE}/pecas", json={"slug": "recurso-indeferimento", "relato": rel}, headers=owner, timeout=AI_TIMEOUT)
        assert r.status_code == 200, r.text
        d = r.json()
        C["pecas"].append(d["peca_id"])
        S["opeca"] = d
        assert d["case_id"] == CASE and d["tipo"] == "recurso" and d["office_id"] and len(d["secoes"]) >= 5 and "fatos" not in d

    def test_lista_e_arquivo_escritorio(self, owner, admin):
        if "opeca" not in S:
            pytest.skip("sem peça")
        r = requests.get(f"{BASE}/office/cases/{CASE}/pecas", headers=owner, timeout=30)
        assert r.status_code == 200 and S["opeca"]["peca_id"] in [p["peca_id"] for p in r.json()]
        pid = S["opeca"]["peca_id"]
        r = requests.get(f"{BASE}/office/pecas/{pid}/arquivo?formato=pdf", headers=owner, timeout=60)
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        r = requests.get(f"{BASE}/office/pecas/{pid}/arquivo?formato=docx", headers=owner, timeout=60)
        assert r.status_code == 200 and r.content[:2] == b"PK"
        # peça do escritório não aparece no endpoint do cliente
        assert requests.get(f"{BASE}/pecas/{pid}/arquivo", headers=owner, timeout=30).status_code == 404


# ---- Drive (não conectado no preview): pedido isento e estorno não quebram
class TestDriveRecibos:
    def test_pedido_isento_e_estorno_concluem(self, admin):
        r = requests.post(f"{BASE}/servicos/relatorio-caso/pedido", json={"forma": "PIX"}, headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        C["pedidos"].append(d["pedido_id"])
        assert d["status"] == "pago" and d["isento"] is True
        r = requests.post(f"{BASE}/estornos", json={"pedido_id": d["pedido_id"], "gatilho": "arrependimento"}, headers=admin, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "sem_valor_pago", r.text  # pedido isento não tem estorno
        assert DB.servico_pedidos.find_one({"pedido_id": d["pedido_id"]})["status"] == "pago"  # iter127: nada muda no pedido isento

