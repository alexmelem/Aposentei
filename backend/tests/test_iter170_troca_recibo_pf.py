"""Iter170: preços do consumidor (= escritório × R$7), Recorrente Consumidor, troca de plano no meio do ciclo, recibo da assinatura e Triagem do advogado."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = BASE + "/api"
T = 60
UTC = timezone.utc


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def pf():
    """Consumidor TEST_ com CPF (seed direto no banco)."""
    uid, tok = seed.criar_usuario("TEST_ Iter170 PF")
    yield {"uid": uid, "tok": tok}
    seed.db.servico_pedidos.delete_many({"user_id": uid})
    seed.db.ilim_pf_usos.delete_many({"user_id": uid})
    seed.db.quizzes.delete_many({"user_id": uid})
    seed.db.triages.delete_many({"user_id": uid})
    seed.apagar(uid, [])


@pytest.fixture(scope="module")
def esc():
    """Dono TEST_ de escritório com e-mail, com o espaço criado pela API."""
    uid, tok = seed.criar_usuario("TEST_ Iter170 Esc")
    seed.db.users.update_one({"user_id": uid}, {"$set": {"email": f"test_iter170_{uuid.uuid4().hex[:6]}@example.com"}})
    r = requests.post(f"{API}/offices", json={"name": "TEST_ Iter170 Esc", "kind": "escritorio"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$set": {"cpf": None}})  # sem CPF: o pedido não gera cobrança no Asaas (baixa manual de admin)
    yield {"uid": uid, "tok": tok, "oid": oid}
    seed.apagar(uid, [oid])


def _sub(oid, plano, ciclo="mensal", dias=15):
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": plano, "periodicidade": ciclo,
                                                                    "pago_ate": datetime.now(UTC) + timedelta(days=dias), "bloqueado": False}}, upsert=True)


# ---------------- catálogo do consumidor: preço = serviço parecido do escritório × R$ 7
PRECOS = {"relatorio-caso": 2100, "relatorio-caso-especial": 4200, "revisao-beneficio": 8400, "pagamento-nao-recebido": 5600, "simulacao-beneficio": 10500,
          "recurso-negativa": 6300, "preparacao-pericia": 3500, "isencao-ir-doenca-grave": 6300, "restituicao-teto": 4200, "guia-contribuicao-atraso": 2100,
          "planejamento-empresario": 14700}


def _itens_pf():
    r = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    itens = d.get("servicos") or d.get("itens") or d.get("vitrine") or []
    if isinstance(itens, dict):
        itens = [x for v in itens.values() if isinstance(v, list) for x in v]
    return {i["slug"]: i for i in itens if isinstance(i, dict) and "slug" in i}, d


def test_catalogo_pf_precos():
    m, d = _itens_pf()
    errados = {s: (m.get(s) or {}).get("preco_centavos") for s, c in PRECOS.items() if (m.get(s) or {}).get("preco_centavos") != c}
    assert not errados, f"preços divergentes: {errados}; chaves: {list(d.keys())}"
    ac = m.get("acompanhamento-caso")
    assert ac and ac.get("modelo") == "assinatura", ac


def test_pedido_usa_novo_preco(admin_tok):
    r = requests.post(f"{API}/servicos/simulacao-beneficio/pedido", json={"forma": "PIX"}, headers=H(admin_tok), timeout=T)
    assert r.status_code == 200, r.text
    pid = r.json()["pedido_id"]
    try:
        assert r.json()["centavos"] == 10500
    finally:
        seed.db.servico_pedidos.delete_one({"pedido_id": pid})


# ---------------- Ilimitado do consumidor
def test_ilim_pf_info_visitante():
    r = requests.get(f"{API}/consumidor/ilimitado", timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ativo"] is False
    p = d["plano"]
    assert p["tabela_mensal"] == 99.9
    cic = {c["ciclo"] if "ciclo" in c else c.get("codigo"): (c["por_mes"], c["total"]) for c in p["ciclos"]}
    assert cic == {"mensal": (99.9, 99.9), "trimestral": (89.91, 269.73), "semestral": (84.92, 509.52), "anual": (79.92, 959.04)}, cic


def test_ilim_pf_admin_sem_custo(admin_tok):
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"ciclo": "mensal", "forma": "PIX"}, headers=H(admin_tok), timeout=T)
    pid = r.json().get("pedido_id") if r.status_code == 200 else None
    try:
        assert r.status_code in (200, 409), r.text
        if r.status_code == 200:
            assert r.json()["status"] == "pago" and r.json()["isento"] is True
            r2 = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"ciclo": "mensal", "forma": "PIX"}, headers=H(admin_tok), timeout=T)
            assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "SV-02"
    finally:
        if pid:
            seed.db.servico_pedidos.delete_one({"pedido_id": pid})


def test_ilim_pf_sem_cpf_422(pf):
    seed.db.users.update_one({"user_id": pf["uid"]}, {"$set": {"cpf": None}})
    try:
        r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"ciclo": "anual", "forma": "PIX"}, headers=H(pf["tok"]), timeout=T)
        assert r.status_code == 422 and r.json()["detail"] == "cpf_obrigatorio", r.text
    finally:
        from conftest import cpf_valido
        seed.db.users.update_one({"user_id": pf["uid"]}, {"$set": {"cpf": cpf_valido()}})


def test_ilim_pf_ativo_libera(pf):
    pid = f"sp_test_{uuid.uuid4().hex[:8]}"
    seed.db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": pf["uid"], "slug": "ilimitado-consumidor", "status": "pago", "centavos": 9990,
                                        "created_at": datetime.now(UTC), "paid_at": datetime.now(UTC), "pago_ate": datetime.now(UTC) + timedelta(days=20)})
    r = requests.get(f"{API}/consumidor/ilimitado", headers=H(pf["tok"]), timeout=T)
    assert r.json()["ativo"] is True, r.text
    # uso justo (iter171): com o plano ativo o serviço só libera depois de usar-ilimitado (até 5 serviços diferentes no mês)
    pg0 = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=H(pf["tok"]), timeout=T).json()
    assert pg0["ilimitado_plano"] is True and pg0["liberado"] is False, pg0
    for sl in ("simulacao-beneficio", "preparacao-pericia"):
        u = requests.post(f"{API}/servicos/{sl}/usar-ilimitado", headers=H(pf["tok"]), timeout=T)
        assert u.status_code == 200, u.text
    pg = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=H(pf["tok"]), timeout=T)
    assert pg.status_code == 200 and pg.json()["liberado"] is True and pg.json()["ilimitado"] is True, pg.text[:300]
    s = requests.post(f"{API}/simulacao/consumidor", json={"sexo": "F", "nascimento": "1968-03-10", "tc_anos": 28, "tc_ec_anos": 25}, headers=H(pf["tok"]), timeout=T)
    assert s.status_code != 402, s.text[:300]
    p = requests.post(f"{API}/pericia/consumidor", json={"tipo": "temporaria", "condicao": "TEST_ lombalgia"}, headers=H(pf["tok"]), timeout=T)
    assert p.status_code != 402, p.text[:300]
    r3 = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"ciclo": "mensal"}, headers=H(pf["tok"]), timeout=T)
    assert r3.status_code == 409 and r3.json()["detail"]["codigo"] == "SV-02"


# ---------------- troca de plano no meio do ciclo
def test_troca_previa(esc):
    _sub(esc["oid"], "ilim_advogado", "mensal", 15)
    r = requests.get(f"{API}/office/billing/troca", params={"plano": "ilim_escritorio", "ciclo": "mensal"}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["troca"] is True and d["permitida"] is True
    assert abs(d["credito"] - 140.10) <= 0.05 and abs(d["a_pagar"] - 379.69) <= 0.05, d
    an = requests.get(f"{API}/office/billing/troca", params={"plano": "ilim_advogado", "ciclo": "anual"}, headers=H(esc["tok"]), timeout=T).json()
    assert an["troca"] is True and an["permitida"] is True
    mesmo = requests.get(f"{API}/office/billing/troca", params={"plano": "ilim_advogado", "ciclo": "mensal"}, headers=H(esc["tok"]), timeout=T).json()
    assert mesmo["troca"] is False and mesmo.get("renovacao_antecipada") is True


def test_troca_menor_bloqueada(esc):
    _sub(esc["oid"], "ilim_escritorio", "mensal", 15)
    d = requests.get(f"{API}/office/billing/troca", params={"plano": "ilim_advogado", "ciclo": "mensal"}, headers=H(esc["tok"]), timeout=T).json()
    assert d["troca"] is True and d["permitida"] is False
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_advogado", "periodicidade": "mensal"}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 400 and r.json()["detail"] == "troca_so_para_maior", r.text


def test_troca_maior_pedido_pago_e_recibo(esc, admin_tok):
    _sub(esc["oid"], "ilim_advogado", "mensal", 15)
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "mensal", "forma": "PIX"}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    o = r.json()
    assert o.get("troca") is True
    desc = [i for i in o["itens"] if i["tipo"] == "desconto"]
    assert desc and desc[0]["valor"] < 0 and abs(desc[0]["valor"] + 140.10) <= 0.05, o["itens"]
    assert abs(o["total"] - 379.69) <= 0.05
    antes = datetime.now(UTC)
    p = requests.post(f"{API}/admin/billing/orders/{o['order_id']}/paid", headers=H(admin_tok), timeout=T)
    assert p.status_code == 200, p.text
    sub = seed.db.subscriptions.find_one({"office_id": esc["oid"]}, {"_id": 0})
    assert sub["plano"] == "ilim_escritorio"
    pa = sub["pago_ate"].replace(tzinfo=UTC)
    assert abs((pa - (antes + timedelta(days=30))).total_seconds()) < 600, f"pago_ate {pa} deveria ser ~pagamento+30d (não somar aos 15 dias antigos)"
    bo = seed.db.billing_orders.find_one({"order_id": o["order_id"]}, {"_id": 0})
    assert bo.get("recibo_em"), "recibo_em não foi preenchido"
    r1 = bo["recibo_em"]
    p2 = requests.post(f"{API}/admin/billing/orders/{o['order_id']}/paid", headers=H(admin_tok), timeout=T)
    assert p2.status_code == 200
    assert seed.db.billing_orders.find_one({"order_id": o["order_id"]}, {"_id": 0})["recibo_em"] == r1, "recibo reenviado na 2ª baixa"


# ---------------- Triagem do advogado
def test_quiz_modo_invalido():
    r = requests.post(f"{API}/ai/quiz/start", json={"modo": "medico"}, timeout=T)
    assert r.status_code == 422


def test_quiz_advogado_logado(pf):
    seed.db.users.update_one({"user_id": pf["uid"]}, {"$set": {"birth_date": None, "sexo": None}})
    r = requests.post(f"{API}/ai/quiz/start", json={"modo": "advogado", "nascimento": "20/05/1962", "sexo": "M", "recebe_beneficio": False},
                      headers=H(pf["tok"]), timeout=90)
    assert r.status_code == 200, r.text
    qid = r.json()["quiz_id"]
    q = seed.db.quizzes.find_one({"quiz_id": qid}, {"_id": 0})
    assert q["modo"] == "advogado"
    qs = [h["q"] for h in q["history"]]
    assert qs == ["Data de nascimento do cliente", "Sexo do cliente", "O cliente já recebe benefício do INSS?"], qs
    txt = (r.json()["step"].get("texto") or r.json()["step"].get("pergunta") or "")
    print("PRIMEIRA PERGUNTA (advogado):", txt)
    assert "cliente" in txt.lower() or "segurad" in txt.lower(), f"1ª pergunta não está em 3ª pessoa: {txt}"
    u = seed.db.users.find_one({"user_id": pf["uid"]}, {"_id": 0, "birth_date": 1, "sexo": 1})
    assert not u.get("birth_date") and not u.get("sexo"), u
    assert seed.db.triages.count_documents({"user_id": pf["uid"]}) == 0


def test_quiz_sem_modo_consumidor():
    r = requests.post(f"{API}/ai/quiz/start", json={"nascimento": "20/05/1962", "sexo": "F"}, timeout=90)
    assert r.status_code == 200, r.text
    qid = r.json()["quiz_id"]
    try:
        q = seed.db.quizzes.find_one({"quiz_id": qid}, {"_id": 0})
        assert q.get("modo") is None
        assert [h["q"] for h in q["history"]] == ["Qual a sua data de nascimento?", "Sexo"]
        print("PRIMEIRA PERGUNTA (consumidor):", r.json()["step"].get("texto"))
    finally:
        seed.db.quizzes.delete_one({"quiz_id": qid})
