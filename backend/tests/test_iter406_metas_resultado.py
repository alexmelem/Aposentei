# Iter406: Meta de Gastos (PUT /office/gastos/metas + aviso diário), Resultado do Mês (GET /office/gastos) e PDF do contador
# Usa o escritório TEST_ de /tmp/iter336.json (python tests/ui_setup_iter336_apoio.py setup). Dados semeados só nesse office_id.
import io
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
OID = ST["owner"]["office_id"]
H_OWN = {"Authorization": f"Bearer {ST['owner']['token']}"}
H_APO = {"Authorization": f"Bearer {ST['apoio']['token']}"}
H_OUT = {"Authorization": f"Bearer {ST['outro']['token']}"}
HOJE = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
ANO, MES = HOJE.year, HOJE.month
MES_S = HOJE.strftime("%Y-%m")
ZERO = {"fornecedores": None, "contas_consumo": None, "salarios": None, "impostos": None, "outras": None}


def _lanc(lid, tipo, desc, valor, cat, pago, removido=None):
    return {"office_id": OID, "lanc_id": lid, "tipo": tipo, "descricao": desc, "valor": valor, "categoria": cat, "pago_em": pago, "removido_em": removido, "vencimento": pago}


@pytest.fixture(scope="module", autouse=True)
def seed():
    d = HOJE.isoformat()
    outro_ano = f"{ANO - 1}-06-10"
    db.gestao_lanc.insert_many([
        _lanc("lc_TEST406r1", "receber", "Honorários A", 5000.0, "honorarios", d),
        _lanc("lc_TEST406r2", "receber", "Honorários removido", 999.0, "honorarios", d, removido=datetime.now(timezone.utc)),
        _lanc("lc_TEST406r3", "receber", "Honorários ano passado", 777.0, "honorarios", outro_ano),
        {**_lanc("lc_TEST406r4", "receber", "Em aberto", 333.0, "honorarios", None)},
        _lanc("lc_TEST406p1", "pagar", "Aluguel", 1200.0, "aluguel", d),
        _lanc("lc_TEST406p2", "pagar", "DAS do Simples", 300.0, "impostos", d),
    ])
    # membro advogado (não-dono) para o 403
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i406adv{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i406 adv", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    inv = requests.post(f"{API}/office/invites", headers=H_OWN, json={"email": f"{uid.lower()}@exemplo.com", "role": "advogado"}, timeout=30)
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {tok}"}, timeout=30) if inv.ok else None
    pytest.ADV = {"Authorization": f"Bearer {tok}"} if acc is not None and acc.ok else None
    yield
    db.gestao_lanc.delete_many({"office_id": OID, "lanc_id": {"$regex": "^lc_TEST406"}})
    db.gasto_metas.delete_many({"office_id": OID})
    db.cobranca_avisos.delete_many({"office_id": OID, "etapa": "meta_gasto"})
    db.office_members.delete_many({"office_id": OID, "user_id": uid})
    db.office_invites.delete_many({"office_id": OID, "email": f"{uid.lower()}@exemplo.com"})
    db.users.delete_one({"user_id": uid, "name": "TEST_i406 adv"})


class TestGastosResultado:
    def test_estrutura_e_valores(self):
        r = requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_OWN, timeout=30)
        assert r.status_code == 200, r.text
        g = r.json()
        for k in ("ano", "meses", "totais", "total", "media_mensal", "receitas", "resultado", "margem", "metas"):
            assert k in g, k
        assert len(g["meses"]) == 12
        m = g["meses"][MES - 1]
        for k in ("fornecedores", "contas_consumo", "salarios", "impostos", "outras", "receitas", "gastos", "resultado"):
            assert isinstance(m[k], (int, float)), k
        assert m["receitas"] == 5000.0, m  # removido e em aberto não entram
        assert m["outras"] == 1200.0 and m["impostos"] == 300.0, m
        assert m["gastos"] == 1500.0 and m["resultado"] == 3500.0, m
        assert g["receitas"] == 5000.0 and g["resultado"] == 3500.0 and g["margem"] == 70.0, g
        assert g["metas"] == ZERO

    def test_ano_anterior_isolado(self):
        g = requests.get(f"{API}/office/gastos", params={"ano": ANO - 1}, headers=H_OWN, timeout=30).json()
        assert g["meses"][5]["receitas"] == 777.0 and g["receitas"] == 777.0 and g["resultado"] == 777.0 and g["margem"] == 100.0

    def test_sem_receita_margem_none_e_outro_escritorio(self):
        g = requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_OUT, timeout=30).json()
        assert g["receitas"] == 0 and g["margem"] is None and g["total"] == 0

    def test_apoio_403(self):
        assert requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_APO, timeout=30).status_code == 403

    def test_sem_auth_401(self):
        assert requests.get(f"{API}/office/gastos", params={"ano": ANO}, timeout=30).status_code in (401, 403)

    def test_ano_invalido_422(self):
        assert requests.get(f"{API}/office/gastos", params={"ano": 1999}, headers=H_OWN, timeout=30).status_code == 422


class TestMetas:
    def test_dono_salva_e_persiste(self):
        r = requests.put(f"{API}/office/gastos/metas", headers=H_OWN, json={"outras": 1000, "impostos": 500.555, "salarios": 0, "fornecedores": None}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["metas"] == {**ZERO, "outras": 1000, "impostos": 500.56}
        g = requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_OWN, timeout=30).json()
        assert g["metas"]["outras"] == 1000 and g["metas"]["impostos"] == 500.56 and g["metas"]["salarios"] is None

    def test_negativo_422(self):
        assert requests.put(f"{API}/office/gastos/metas", headers=H_OWN, json={"outras": -1}, timeout=30).status_code == 422

    def test_apoio_403(self):
        assert requests.put(f"{API}/office/gastos/metas", headers=H_APO, json={"outras": 1}, timeout=30).status_code == 403

    def test_advogado_403(self):
        if not pytest.ADV:
            pytest.skip("convite advogado falhou")
        r = requests.put(f"{API}/office/gastos/metas", headers=pytest.ADV, json={"outras": 1}, timeout=30)
        assert r.status_code == 403, r.text
        g = requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_OWN, timeout=30).json()
        assert g["metas"]["outras"] != 1

    def test_outro_escritorio_nao_ve_metas(self):
        g = requests.get(f"{API}/office/gastos", params={"ano": ANO}, headers=H_OUT, timeout=30).json()
        assert g["metas"] == ZERO


class TestPdfContador:
    def test_pdf_tem_gastos_por_categoria(self):
        from pypdf import PdfReader
        r = requests.get(f"{API}/office/conferencia-nf/pdf", params={"mes": MES_S}, headers=H_OWN, timeout=60)
        assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200]
        t = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
        flat = " ".join(t.split())
        assert "Gastos por categoria (pagos no mês)" in flat, flat[:800]
        for s in ("Outras despesas", "Impostos e guias", "Total de gastos", "Recebido no Financeiro", "Resultado do mês"):
            assert s in flat, s
        assert "1.500,00" in flat and "5.000,00" in flat and "3.500,00" in flat, flat[:1500]

    def test_pdf_apoio_403_e_mes_invalido(self):
        assert requests.get(f"{API}/office/conferencia-nf/pdf", params={"mes": MES_S}, headers=H_APO, timeout=30).status_code == 403
        assert requests.get(f"{API}/office/conferencia-nf/pdf", params={"mes": "2026-1"}, headers=H_OWN, timeout=30).status_code == 422
