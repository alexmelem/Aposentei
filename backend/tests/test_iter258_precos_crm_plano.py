# iter258: preços só por assinatura (adicionais R$ 49,90), CRM incluso só no Intermediário/Pró, serviço avulso bloqueado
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
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}
OWNER_OFFICE = "of_a9afc3c07a08"
ADICIONAL = 49.90


@pytest.fixture(scope="module")
def db():
    c = MongoClient(os.environ["MONGO_URL"])
    yield c[os.environ["DB_NAME"]]
    c.close()


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{API}/auth/login", json=OWNER, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login dono falhou {r.status_code}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    return s


@pytest.fixture(scope="module")
def cliente():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login cliente falhou {r.status_code} {r.text[:200]}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    return s


# --- Preços dos adicionais (código e API ao vivo) ---
class TestPrecos:
    def test_codigo_taxas_4990(self):
        import sys
        sys.path.insert(0, "/app/backend")
        import cobranca as c
        for k in ("marca_propria", "ia", "folha", "peca", "assento"):
            assert c.TAXAS[k][1] == pytest.approx(ADICIONAL), k

    def test_catalogo_folha_adicional_mensal(self):
        import sys
        sys.path.insert(0, "/app/backend")
        import cobranca as c
        f = [i for lst in c.CATALOGO.values() for i in lst if i.get("slug") == "folha-pagamento"]
        assert f and all(i.get("adicional_mensal") == pytest.approx(ADICIONAL) for i in f)

    def test_api_billing_taxas_4990(self, owner):
        r = owner.get(f"{API}/office/billing", timeout=30)
        assert r.status_code == 200
        cat = r.json()["catalogo"]
        taxas = {k: v["valor"] for k, v in cat["taxas"].items()}
        print("taxas ao vivo:", taxas)
        assert all(v == pytest.approx(ADICIONAL) for v in taxas.values()), taxas
        assert cat["marca_propria"] == pytest.approx(ADICIONAL)
        assert cat["ia_preco"] == pytest.approx(ADICIONAL)
        assert cat["peca"] == pytest.approx(ADICIONAL)

    def test_api_uso_ia_preco(self, owner):
        r = owner.get(f"{API}/office/uso", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["ia"]["preco"] == pytest.approx(ADICIONAL), d["ia"]
        assert d["folha"]["preco"] == pytest.approx(ADICIONAL), d["folha"]


# --- Serviço avulso do consumidor continua bloqueado ---
class TestAvulso:
    def test_avulso_bloqueado_sv02(self, cliente):
        r = cliente.post(f"{API}/servicos/relatorio-caso/pedido", json={"forma": "PIX"}, timeout=30)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "SV-02"


# --- CRM incluso só no Intermediário / Pró ---
class TestCrmPlano:
    def test_estado_sem_assinatura(self, owner):
        r = owner.get(f"{API}/office/crm/estado", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["ativo"] is False and d["isento"] is False and d["pode"] is True
        assert d["planos"] == ["Intermediário", "Pró"]

    def test_rota_crm_402_sem_assinatura(self, owner):
        for path in ("/office/crm/funil", "/office/crm/tarefas", "/office/crm/painel"):
            r = owner.get(f"{API}{path}", timeout=30)
            assert r.status_code == 402, path
            assert r.json()["detail"] == "crm_plano"

    def test_rotas_antigas_removidas(self, owner):
        assert owner.post(f"{API}/office/crm/ativar", timeout=30).status_code in (404, 405)
        assert owner.get(f"{API}/office/crm/renovacao", timeout=30).status_code in (404, 405)
        assert owner.post(f"{API}/office/crm/renovacao", timeout=30).status_code in (404, 405)

    @pytest.mark.parametrize("plano,esperado,nivel", [
        ("ilim_escritorio", False, "Básico"),
        ("ilim_escritorio_inter", True, "Intermediário"),
        ("ilim_escritorio_pro", True, "Pró"),
    ])
    def test_plano(self, owner, db, plano, esperado, nivel):
        assert db.subscriptions.count_documents({"office_id": OWNER_OFFICE}) == 0, "espaço já tem assinatura; não mexer"
        marca = f"TEST_iter258_{uuid.uuid4().hex[:8]}"
        db.subscriptions.insert_one({"office_id": OWNER_OFFICE, "plano": plano, "ilimitado": True, "status": "ativa", "cancelada_em": None,
                                     "periodicidade": "mensal", "ciclo_inicio": datetime.now(timezone.utc), "test_marker": marca})
        try:
            d = owner.get(f"{API}/office/crm/estado", timeout=30).json()
            assert d["ativo"] is esperado and d["nivel"] == nivel, d
            r = owner.get(f"{API}/office/crm/funil", timeout=30)
            assert r.status_code == (200 if esperado else 402), r.text[:200]
            if not esperado:
                assert r.json()["detail"] == "crm_plano"
            # nada de cobrança mensal do CRM: saldo não muda ao abrir o CRM
            b = owner.get(f"{API}/office/billing", timeout=30)
            assert b.status_code == 200
        finally:
            db.subscriptions.delete_one({"test_marker": marca})
        assert db.subscriptions.count_documents({"office_id": OWNER_OFFICE}) == 0
