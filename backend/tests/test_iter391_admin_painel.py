# Iter391: painel da equipe — Resumo do negócio, Painel de Taxas (Conta Digital), Escritórios (busca, ficha, cortesia, suspender/reativar ES-01)
# Pré-requisito: python ui_setup_iter387_modelos.py setup (escritório TEST em /tmp/iter387.json)
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TZ = ZoneInfo("America/Sao_Paulo")
ST = json.load(open("/tmp/iter387.json"))
OID = ST["office_id"]
OWNER = {"Authorization": f"Bearer {ST['token']}", "X-Office-Id": OID}
TAG = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def seed_tx():
    agora = datetime.now(timezone.utc)
    t = datetime.now(TZ)
    prev = datetime(t.year - (t.month == 1), 12 if t.month == 1 else t.month - 1, 15, tzinfo=TZ).astimezone(timezone.utc)
    base = {"office_id": OID, "tipo": "COBRANCA", "forma": "PIX", "em": agora, "lembrete_em": None}
    docs = [
        {**base, "asaas_id": f"pay_TEST_{TAG}_1", "status": "RECEIVED", "valor": 100.0, "taxa_pct": 2.0, "pago_em": agora},
        {**base, "asaas_id": f"pay_TEST_{TAG}_2", "status": "CONFIRMED", "valor": 250.5, "taxa_pct": 1.5, "pago_em": agora},
        {**base, "asaas_id": f"pay_TEST_{TAG}_3", "status": "PENDING", "valor": 999.0, "taxa_pct": 2.0},
        {**base, "asaas_id": f"pay_TEST_{TAG}_4", "status": "RECEIVED", "valor": 50.0, "taxa_pct": 2.0, "pago_em": prev},
    ]
    yield docs, f"{t.year}-{t.month:02d}", f"{prev.astimezone(TZ).year}-{prev.astimezone(TZ).month:02d}"
    db.baas_transacoes.delete_many({"asaas_id": {"$in": [d["asaas_id"] for d in docs]}})


# --- autorização
@pytest.mark.parametrize("path", ["/admin/resumo", "/admin/baas/taxas", "/admin/escritorios", f"/admin/escritorios/{OID}"])
def test_non_admin_403(path):
    r = requests.get(API + path, headers=OWNER, timeout=30)
    assert r.status_code == 403, r.text


def test_non_admin_post_403():
    r1 = requests.post(f"{API}/admin/escritorios/{OID}/creditos", headers=OWNER, json={"quantidade": 5, "motivo": "abc"}, timeout=30)
    r2 = requests.post(f"{API}/admin/escritorios/{OID}/ativo", headers=OWNER, json={"ativo": False}, timeout=30)
    assert r1.status_code == 403 and r2.status_code == 403


# --- resumo
def test_resumo_shape(adm):
    r = requests.get(f"{API}/admin/resumo", headers=adm, timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    for k in ("receita_mes", "assinantes", "por_plano", "inadimplentes", "creditos_vendidos_mes", "creditos_usados_mes", "taxa_conta_digital_mes", "contas_digitais", "escritorios"):
        assert k in d, k
    assert isinstance(d["por_plano"], dict) and isinstance(d["escritorios"], int) and isinstance(d["receita_mes"], (int, float))
    assert sum(d["por_plano"].values()) == d["assinantes"]


# --- taxas
def test_taxas_12_meses_e_calculo(adm, seed_tx):
    docs, mes, mes_ant = seed_tx
    antes = requests.get(f"{API}/admin/baas/taxas?meses=12", headers=adm, timeout=60).json()
    db.baas_transacoes.insert_many([dict(x) for x in docs])
    r = requests.get(f"{API}/admin/baas/taxas?meses=12", headers=adm, timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert len(d["meses"]) == 12 and d["meses"][-1]["mes"] == mes
    assert [m["mes"] for m in d["meses"]] == sorted(m["mes"] for m in d["meses"])
    cur_a = next(m for m in antes["meses"] if m["mes"] == mes)
    cur = next(m for m in d["meses"] if m["mes"] == mes)
    assert cur["cobrancas"] - cur_a["cobrancas"] == 2
    assert round(cur["taxa"] - cur_a["taxa"], 2) == round(2.0 + 3.76, 2)  # 100*2% + 250.5*1.5% = 3.7575 -> 3.76
    assert round(cur["recebido"] - cur_a["recebido"], 2) == 350.5
    prv = next(m for m in d["meses"] if m["mes"] == mes_ant)
    prv_a = next(m for m in antes["meses"] if m["mes"] == mes_ant)
    assert round(prv["taxa"] - prv_a["taxa"], 2) == 1.0
    of = next(x for x in d["escritorios"] if x["office_id"] == OID)
    assert of["cobrancas"] == 3 and of["taxa"] == 6.76 and of["recebido"] == 400.5 and of["nome"].startswith("TEST_i387")
    assert [x["taxa"] for x in d["escritorios"]] == sorted((x["taxa"] for x in d["escritorios"]), reverse=True)
    assert round(d["total_taxa"] - antes["total_taxa"], 2) == 6.76
    assert "taxa_atual" in d


def test_taxas_meses_clamp(adm):
    assert len(requests.get(f"{API}/admin/baas/taxas?meses=100", headers=adm, timeout=60).json()["meses"]) == 36
    assert len(requests.get(f"{API}/admin/baas/taxas?meses=0", headers=adm, timeout=60).json()["meses"]) == 1


# --- escritórios
def test_lista_esconde_test_por_padrao(adm):
    d = requests.get(f"{API}/admin/escritorios?q=TEST_i387", headers=adm, timeout=30).json()
    assert all(x["office_id"] != OID for x in d)
    d2 = requests.get(f"{API}/admin/escritorios?q=TEST_i387&teste=true", headers=adm, timeout=30).json()
    hit = next(x for x in d2 if x["office_id"] == OID)
    assert hit["ativo"] is True and hit["perfil"] == "Advocacia"


def test_busca_por_email_do_membro(adm):
    em = db.office_members.find_one({"office_id": OID})["email"]
    d = requests.get(f"{API}/admin/escritorios", params={"q": em.upper(), "teste": "true"}, headers=adm, timeout=30).json()
    assert any(x["office_id"] == OID for x in d)


def test_ficha(adm):
    r = requests.get(f"{API}/admin/escritorios/{OID}", headers=adm, timeout=30)
    assert r.status_code == 200
    d = r.json()
    for k in ("assinatura", "equipe", "creditos", "uso_30_dias", "pagamentos", "conta_digital"):
        assert k in d
    assert d["equipe"] and d["equipe"][0]["role"] == "proprietario"
    assert "saldo" in d["creditos"]
    assert requests.get(f"{API}/admin/escritorios/of_naoexiste_x", headers=adm, timeout=30).status_code == 404


def test_cortesia_creditos(adm):
    s0 = requests.get(f"{API}/admin/escritorios/{OID}", headers=adm, timeout=30).json()["creditos"]["saldo"]
    r = requests.post(f"{API}/admin/escritorios/{OID}/creditos", headers=adm, json={"quantidade": 7, "motivo": "TEST cortesia QA"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["creditos"]["saldo"] == s0 + 7
    g = db.credit_grants.find_one({"office_id": OID, "origem": {"$regex": "^cortesia_admin"}}, {"_id": 0})
    assert g and g["tipo"] == "avulso" and g["motivo"] == "TEST cortesia QA" and g["valor_pago"] == 0
    assert requests.get(f"{API}/admin/escritorios/{OID}", headers=adm, timeout=30).json()["creditos"]["saldo"] == s0 + 7


@pytest.mark.parametrize("body", [{"quantidade": 0, "motivo": "abc"}, {"quantidade": 5, "motivo": "a"}, {"quantidade": 10001, "motivo": "abc"}])
def test_cortesia_validacao(adm, body):
    assert requests.post(f"{API}/admin/escritorios/{OID}/creditos", headers=adm, json=body, timeout=30).status_code == 422


def test_cortesia_404(adm):
    assert requests.post(f"{API}/admin/escritorios/of_naoexiste_x/creditos", headers=adm, json={"quantidade": 1, "motivo": "abc"}, timeout=30).status_code == 404


def test_suspender_e_reativar(adm):
    ok = requests.get(f"{API}/office/conta-digital", headers=OWNER, timeout=30)
    assert ok.status_code == 200, ok.text
    try:
        r = requests.post(f"{API}/admin/escritorios/{OID}/ativo", headers=adm, json={"ativo": False, "motivo": "TEST QA"}, timeout=30)
        assert r.status_code == 200 and r.json()["ativo"] is False
        for p in ("/office/conta-digital", "/office/crm/clientes"):
            b = requests.get(API + p, headers=OWNER, timeout=30)
            assert b.status_code == 403, (p, b.status_code)
            assert b.json()["detail"]["codigo"] == "ES-09"
        lst = requests.get(f"{API}/admin/escritorios?q=TEST_i387&teste=true", headers=adm, timeout=30).json()
        assert next(x for x in lst if x["office_id"] == OID)["ativo"] is False
    finally:
        r2 = requests.post(f"{API}/admin/escritorios/{OID}/ativo", headers=adm, json={"ativo": True}, timeout=30)
    assert r2.status_code == 200 and r2.json()["ativo"] is True
    assert requests.get(f"{API}/office/conta-digital", headers=OWNER, timeout=30).status_code == 200


def test_ativo_404(adm):
    assert requests.post(f"{API}/admin/escritorios/of_naoexiste_x/ativo", headers=adm, json={"ativo": True}, timeout=30).status_code == 404
