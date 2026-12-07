# Iter 185: tudo por assinatura (sem "Recorrente"), 3 planos do consumidor por créditos, margem da IA (30%) e combo nos adicionais do profissional.
# Nunca cria cobrança real: assinatura/créditos com a conta admin (isenta); pedido do escritório roda em processo com _asaas mockado.
import asyncio
import math
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
PRECOS_PF = {"ilim_consumidor": 49.9, "ilim_consumidor_inter": 149.9, "ilim_consumidor_pro": 229.9}


def H(t):
    return {"Authorization": f"Bearer {t}"}


def now():
    return datetime.now(timezone.utc)


def _tok(r):
    j = r.json()
    return j.get("session_token") or j.get("token") or j.get("access_token")


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{API}/auth/admin/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code} {r.text[:200]}")
    t = _tok(r)
    me = requests.get(f"{API}/auth/me", headers=H(t), timeout=30).json()
    me = me.get("user", me)
    pre = {p["pedido_id"] for p in db.servico_pedidos.find({"user_id": me["user_id"], "slug": {"$in": ["ilimitado-consumidor", "creditos-extra-pf"]}}, {"pedido_id": 1})}
    pre_usos = {str(x["_id"]) for x in db.ilim_pf_usos.find({"user_id": me["user_id"]}, {"_id": 1})}
    yield {"t": t, "uid": me["user_id"]}
    # limpeza: só o que este teste criou
    db.servico_pedidos.delete_many({"user_id": me["user_id"], "slug": {"$in": ["ilimitado-consumidor", "creditos-extra-pf"]}, "pedido_id": {"$nin": list(pre)}})
    for x in list(db.ilim_pf_usos.find({"user_id": me["user_id"]}, {"_id": 1})):
        if str(x["_id"]) not in pre_usos:
            db.ilim_pf_usos.delete_one({"_id": x["_id"]})


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("client login failed")
    t = _tok(r)
    me = requests.get(f"{API}/auth/me", headers=H(t), timeout=30).json()
    return {"t": t, "uid": me.get("user", me)["user_id"]}


@pytest.fixture(scope="module")
def dono():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"owner login failed {r.status_code}")
    return {"t": _tok(r), "uid": "user_b97dfe64915f", "office_id": "of_a9afc3c07a08"}


# --- Textos: nenhum "Recorrente"
def test_sem_recorrente_em_arquivos():
    achados = []
    for base in ("/app/frontend/app", "/app/frontend/src"):
        for p in Path(base).rglob("*.ts*"):
            for i, ln in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                if "Recorrente" in ln:
                    achados.append(f"{p}:{i}")
    for f in ("/app/backend/server.py", "/app/backend/landing_template.html", "/app/backend/cobranca.py", "/app/backend/catalogo.py"):
        for i, ln in enumerate(Path(f).read_text(errors="ignore").splitlines(), 1):
            if "Recorrente" in ln:
                achados.append(f"{f}:{i}")
    assert not achados, achados


def test_conheca_textos():
    r = requests.get(f"{API}/conheca", timeout=60)
    assert r.status_code == 200
    h = r.text
    assert "Recorrente" not in h
    assert re.search(r"<p class=['\"]inc['\"]><b>Tudo incluído na assinatura", h), "falta <p class='inc'>Tudo incluído na assinatura"
    assert "créditos por mês" in h


def test_nomes_planos():
    r = requests.get(f"{API}/consumidor/ilimitado", timeout=30)
    nomes = [p["nome"] for p in r.json()["planos"]]
    assert nomes == ["Assinatura Básico", "Assinatura Intermediário", "Assinatura Pró"], nomes
    import sys
    sys.path.insert(0, "/app/backend")
    import cobranca
    todos = {v["nome"] for v in cobranca.ILIMITADOS.values()}
    for n in ("Assinatura Advogado", "Assinatura Escritório", "Assinatura Contador", "Assinatura Empresa"):
        assert n in todos, (n, todos)


# --- Planos do consumidor
def test_consumidor_planos_publico():
    r = requests.get(f"{API}/consumidor/ilimitado", timeout=30)
    assert r.status_code == 200
    j = r.json()
    m = j["maior_servico_creditos"]
    assert m == 147, m
    pl = {p["plano"]: p for p in j["planos"]}
    assert len(pl) == 3
    for k, mult in (("ilim_consumidor", 1), ("ilim_consumidor_inter", 3), ("ilim_consumidor_pro", 5)):
        assert pl[k]["tabela_mensal"] == PRECOS_PF[k], (k, pl[k]["tabela_mensal"])
        assert pl[k]["limite_mes"] == mult * m
        pac = pl[k]["pacotes_uso"]
        assert [x["creditos"] for x in pac] == [m, 2 * m, 3 * m]
        for x in pac:
            assert abs(x["valor"] - round(x["creditos"] * PRECOS_PF[k] / (mult * m), 2)) < 0.02
    assert j["uso"] is None and j["ativo"] is False


def test_catalogo_perfis():
    for perfil in ("escritorio", "contabil", "empresa"):
        r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=30)
        assert r.status_code == 200
        its = r.json() if isinstance(r.json(), list) else (r.json().get("itens") or r.json().get("servicos") or [])
        assert its, perfil
        ruins = [i.get("slug") for i in its if i.get("vantagem_plano") or i.get("rotulo_plano")]
        assert not ruins, (perfil, ruins[:5])
    r = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=30)
    its = r.json() if isinstance(r.json(), list) else (r.json().get("itens") or r.json().get("servicos") or [])
    assert any(i.get("vantagem_plano") or i.get("rotulo_plano") for i in its), "consumidor deveria manter vantagem/rotulo"


# --- Assinatura (admin isento) -> uso por créditos -> limite -> pacotes
def test_assinatura_creditos_fluxo(adm):
    h = H(adm["t"])
    r = requests.post(f"{API}/servicos/simulacao-beneficio/usar-ilimitado", headers=h, timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "ilimitado_inativo", r.text
    r = requests.post(f"{API}/consumidor/ilimitado/creditos", headers=h, json={"creditos": 147, "forma": "PIX"}, timeout=30)
    assert r.status_code == 402
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", headers=h, json={"plano": "ilim_consumidor_xx"}, timeout=30)
    assert r.status_code == 422
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", headers=h, json={"plano": "ilim_consumidor", "ciclo": "mensal", "forma": "PIX"}, timeout=30)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["status"] == "pago" and p["isento"] is True and p["plano"] == "ilim_consumidor"
    assert "Assinatura Básico" in p["nome"]
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", headers=h, json={"plano": "ilim_consumidor_pro"}, timeout=30)
    assert r.status_code == 409
    j = requests.get(f"{API}/consumidor/ilimitado", headers=h, timeout=30).json()
    assert j["ativo"] is True
    u = j["uso"]
    assert u["plano"] == "ilim_consumidor" and u["limite"] == 147 and u["usados"] == 0 and u["restante"] == 147 and u["extras"] == 0, u
    # consome serviços pelo preço avulso em reais
    cat = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()
    cat = cat if isinstance(cat, list) else (cat.get("itens") or cat.get("servicos"))
    avulsos = sorted([i for i in cat if i.get("modelo") == "avulso" and i.get("preco_centavos")], key=lambda i: -i["preco_centavos"])
    grande = avulsos[0]
    cr = int(round(grande["preco_centavos"] / 100))
    r = requests.post(f"{API}/servicos/{grande['slug']}/usar-ilimitado", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["usados"] == cr and r.json()["restante"] == 147 - cr
    # repetir o mesmo serviço no mês não consome de novo
    r = requests.post(f"{API}/servicos/{grande['slug']}/usar-ilimitado", headers=h, timeout=30)
    assert r.status_code == 200 and r.json()["usados"] == cr
    outro = next(i for i in avulsos[1:] if int(round(i["preco_centavos"] / 100)) > 147 - cr)
    r = requests.post(f"{API}/servicos/{outro['slug']}/usar-ilimitado", headers=h, timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "limite_uso_mes", r.text
    # pacote inválido / válido
    r = requests.post(f"{API}/consumidor/ilimitado/creditos", headers=h, json={"creditos": 100, "forma": "PIX"}, timeout=30)
    assert r.status_code == 400
    r = requests.post(f"{API}/consumidor/ilimitado/creditos", headers=h, json={"creditos": 147, "forma": "PIX"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pago" and r.json()["centavos"] == 4990
    u = requests.get(f"{API}/consumidor/ilimitado", headers=h, timeout=30).json()["uso"]
    assert u["extras"] == 147 and u["limite"] == 294 and u["restante"] == 294 - cr, u
    r = requests.post(f"{API}/servicos/{outro['slug']}/usar-ilimitado", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["usados"] == cr + int(round(outro["preco_centavos"] / 100))


# --- Margem da IA (admin)
def test_margem_ia(adm, cli):
    h = H(adm["t"])
    assert requests.get(f"{API}/admin/ia/margem", headers=H(cli["t"]), timeout=30).status_code in (401, 403)
    had = db.app_settings.find_one({"key": "precos_planos"})
    ids = []
    rid = "TEST_" + uuid.uuid4().hex[:8]
    db.ai_custos.insert_one({"test_id": rid, "user_id": cli["uid"], "office_id": None, "custo_brl": 9_000_000.0, "at": now(), "mes": now().strftime("%Y-%m"), "servico": "TEST_margem"})
    try:
        r = requests.get(f"{API}/admin/ia/margem", headers=h, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["limite_pct"] == 30
        pf = {p["perfil"]: p for p in j["perfis"]}
        assert set(pf) == {"consumidor", "escritorio", "contabil", "empresa"}
        c = pf["consumidor"]
        for k in ("custo_ia", "receita_mes", "pct", "acima", "planos"):
            assert k in c
        assert c["custo_ia"] >= 9_000_000
        if not c["receita_mes"]:
            pytest.skip("sem receita do consumidor no período: sem sugestão")
        assert c["acima"] is True and c["pct"] > 30
        fator = c["custo_ia"] / (0.3 * c["receita_mes"])
        for p in c["planos"]:
            assert p["mensal_atual"] == PRECOS_PF[p["plano"]]
            assert abs(p["mensal_sugerido"] - (math.ceil(p["mensal_atual"] * fator) - 0.1)) < 0.05, p
        # MG-01: plano de outro perfil
        r = requests.post(f"{API}/admin/ia/margem/aplicar", headers=h, json={"perfil": "consumidor", "mensal": {"ilim_escritorio": 999}, "responsavel": "TEST_resp"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MG-01", r.text
        # aplicar novo preço e conferir
        r = requests.post(f"{API}/admin/ia/margem/aplicar", headers=h, json={"perfil": "consumidor", "mensal": {"ilim_consumidor": 59.9}, "responsavel": "TEST_resp"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["planos"][0]["mensal"] == 59.9
        pl = {p["plano"]: p for p in requests.get(f"{API}/consumidor/ilimitado", timeout=30).json()["planos"]}
        assert pl["ilim_consumidor"]["tabela_mensal"] == 59.9
        assert db.precos_planos_log.find_one({"responsavel": "TEST_resp", "perfil": "consumidor", "depois.ilim_consumidor": 59.9})
    finally:
        db.ai_custos.delete_many({"test_id": rid})
        requests.post(f"{API}/admin/ia/margem/aplicar", headers=h, json={"perfil": "consumidor", "mensal": PRECOS_PF, "responsavel": "TEST_resp restaurar"}, timeout=30)
        if not had:
            db.app_settings.delete_one({"key": "precos_planos"})
        db.precos_planos_log.delete_many({"responsavel": {"$in": ["TEST_resp", "TEST_resp restaurar"]}})
    pl = {p["plano"]: p for p in requests.get(f"{API}/consumidor/ilimitado", timeout=30).json()["planos"]}
    assert all(pl[k]["tabela_mensal"] == v for k, v in PRECOS_PF.items()), pl


# --- Combo profissional (adicional com 10% quando usa serviço ligado)
def test_combo_funcoes(dono):
    rid = "TEST_mr_" + uuid.uuid4().hex[:8]
    h = H(dono["t"])
    r0 = requests.get(f"{API}/espaco/funcoes", headers=h, timeout=30)
    assert r0.status_code == 200, r0.text
    peca0 = next(a for a in r0.json()["plano"]["adicionais"] if a["chave"] == "peca")
    assert peca0["preco_combo"] is None
    db.motor_resultados.insert_one({"rid": rid, "office_id": dono["office_id"], "user_id": dono["uid"], "slug": "recurso-indeferimento", "dados": {}, "em": now()})
    try:
        j = requests.get(f"{API}/espaco/funcoes", headers=h, timeout=30).json()
        peca = next(a for a in j["plano"]["adicionais"] if a["chave"] == "peca")
        assert peca["preco_combo"] == round(peca["preco"] * 0.9, 2) and peca["combo_de"], peca
        ia = next(a for a in j["plano"]["adicionais"] if a["chave"] == "ia")
        assert ia["preco_combo"] is None
    finally:
        db.motor_resultados.delete_many({"rid": rid})


def test_combo_billing_order_em_processo(monkeypatch):
    import sys
    sys.path.insert(0, "/app/backend")
    import server
    rid = "TEST_mr_" + uuid.uuid4().hex[:8]
    oid = "of_a9afc3c07a08"

    async def fake_asaas(*a, **k):
        return {"id": "TEST_pay_" + uuid.uuid4().hex[:8], "invoiceUrl": "https://example.com/TEST_inv"}

    async def fake_cust(u):
        return "TEST_cus"

    monkeypatch.setattr(server, "_asaas", fake_asaas)
    monkeypatch.setattr(server, "_asaas_customer", fake_cust)
    monkeypatch.setattr(server, "_notify_admin_bg", lambda *a, **k: None)
    db.motor_resultados.insert_one({"rid": rid, "office_id": oid, "user_id": "user_b97dfe64915f", "slug": "recurso-indeferimento", "dados": {}, "em": now()})
    criados = []

    async def run():
        office = await server.db.offices.find_one({"office_id": oid}, {"_id": 0})
        ctx = {"office": office, "office_id": oid, "user_id": "user_b97dfe64915f", "role": "proprietario", "isento": False}
        o = await server.office_billing_order(server.BillingOrderIn(plano="ilim_escritorio", periodicidade="mensal", peca=True, forma="BOLETO"), ctx=ctx)
        criados.append(o["order_id"])
        return o

    try:
        o = asyncio.run(run())
        it = next(i for i in o["itens"] if i["codigo"] == "peca")
        assert it["valor"] == round(server._cob.TAXAS["peca"][1] * 0.9, 2) and it.get("combo") is True, it
        assert "10% de desconto" in it["descricao"]
    finally:
        db.motor_resultados.delete_many({"rid": rid})
        if criados:
            db.billing_orders.delete_many({"order_id": {"$in": criados}})
