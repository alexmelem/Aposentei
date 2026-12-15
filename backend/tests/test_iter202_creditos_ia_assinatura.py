"""Iter202: modelo v4 de cobrança — sem compra avulsa; assinaturas Básico/Intermediário/Pró com 5/10/20 créditos de IA (1 por serviço com IA,
0 para cálculo), pacotes 5/10/20 iguais em todas as contas, ciclos mensal/semestral/anual (0/10/20%)."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
load_dotenv('/app/frontend/.env')
import iter169_seed as seed  # noqa: E402

UTC = timezone.utc
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
T = 60
PRECOS = {"Básico": (5, 49.9), "Intermediário": (10, 149.9), "Pró": (20, 229.9)}
PACOTES = [(5, 49.9), (10, 99.8), (20, 199.6)]
IA_PF = ["relatorio-caso", "relatorio-caso-especial", "revisao-beneficio", "pagamento-nao-recebido", "recurso-negativa", "preparacao-pericia"]


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def _mes():
    b = datetime.now(UTC) - timedelta(hours=3)
    return datetime(b.year, b.month, 1, 3, tzinfo=UTC)


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"login cliente falhou {r.status_code} {r.text[:200]}")
    j = r.json()
    return {"tok": j.get("session_token") or j.get("token"), "uid": (j.get("user") or {}).get("user_id") or "user_8d064c01ccbb"}


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    j = r.json()
    return {"tok": j["session_token"], "uid": j["user"]["user_id"]}


def _planos_ok(planos, perfil):
    assert len(planos) == 3, planos
    for p in planos:
        lim, tab = PRECOS[p["nivel"]]
        assert p["limite_mes"] == lim and p["tabela_mensal"] == tab, (perfil, p["plano"], p["limite_mes"], p["tabela_mensal"])
        assert {c["ciclo"]: c["desconto"] for c in p["ciclos"]} == {"mensal": 0, "semestral": 10, "anual": 20}, p["ciclos"]
        assert [(x["creditos"], x["valor"]) for x in p["pacotes_uso"]] == PACOTES, p["pacotes_uso"]


# ---------------- planos e pacotes
def test_consumidor_planos():
    r = requests.get(f"{API}/consumidor/ilimitado", timeout=T)
    assert r.status_code == 200
    _planos_ok(r.json()["planos"], "consumidor")


@pytest.mark.parametrize("perfil", ["escritorio", "contabil", "empresa"])
def test_planos_profissionais(perfil):
    """Especificação v1.0: preço e franquia de core/precos (Básico 69,90; Intermediário 149,90; Pró 229,90; Volume 399,00 no contábil e na empresa)."""
    from core import precos as P
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=T)
    assert r.status_code == 200
    planos = r.json()["planos"]
    assert len(planos) == len(P.degraus(perfil)), planos
    for p in planos:
        pl = P.plano(perfil, p["codigo"])
        assert p["tabela_mensal"] == float(pl.mensal) and p["limite_mes"] == P.franquia(perfil, pl.codigo).get("leituras", 0), p
        assert [(x["creditos"], x["valor"]) for x in p["pacotes_uso"]] == [(5, 18.0), (10, 36.0), (20, 72.0)], p["pacotes_uso"]


def test_catalogo_consumidor_creditos_ia():
    j = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=T).json()
    assert j["so_assinatura"] is True
    cr = {i["slug"]: i["creditos_ia"] for i in j["itens"]}
    for s in IA_PF:
        assert cr[s] == 1, (s, cr[s])
    for s in ("diagnostico-caso", "simulacao-beneficio", "planejamento-empresario", "acompanhamento-caso"):
        assert cr[s] == 0, (s, cr[s])


# ---------------- sem compra avulsa
@pytest.mark.parametrize("slug", ["relatorio-caso", "revisao-beneficio"])
def test_pedido_avulso_bloqueado(cli, slug):
    r = requests.post(f"{API}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=H(cli["tok"]), timeout=T)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SV-02", r.text[:300]


def test_pagina_servico_credito(cli):
    r = requests.get(f"{API}/servicos/relatorio-caso/pagina", headers=H(cli["tok"]), timeout=T)
    assert r.status_code == 200, r.text[:200]
    assert r.json()["item"]["creditos_ia"] == 1


# ---------------- consumo do assinante consumidor (pedido pago de teste gravado no banco)
@pytest.fixture(scope="module")
def assinante(cli):
    pid, t0 = f"TEST_sp_{uuid.uuid4().hex[:10]}", datetime.now(UTC)
    antes = {x["slug"] for x in seed.db.ilim_pf_usos.find({"user_id": cli["uid"], "mes": _mes()}, {"slug": 1})}
    seed.db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": cli["uid"], "slug": "ilimitado-consumidor", "plano": "ilim_consumidor", "nome": "TEST_ Básico",
                                        "centavos": 4990, "periodicidade": "mensal", "status": "pago", "isento": True, "paid_at": datetime.now(UTC),
                                        "pago_ate": datetime.now(UTC) + timedelta(days=20), "created_at": datetime.now(UTC)})
    yield cli
    seed.db.servico_pedidos.delete_one({"pedido_id": pid})
    novos = [s for s in IA_PF + ["planejamento-empresario"] if s not in antes]
    seed.db.ilim_pf_usos.delete_many({"user_id": cli["uid"], "mes": _mes(), "slug": {"$in": novos}})
    seed.db.pf_avisos_creditos.delete_many({"user_id": cli["uid"], "mes": _mes()})
    seed.db.notifications.delete_many({"user_id": cli["uid"], "title": "Seus créditos estão acabando", "created_at": {"$gte": t0}})


def test_pf_consumo_creditos(assinante):
    h = H(assinante["tok"])
    info = requests.get(f"{API}/consumidor/ilimitado", headers=h, timeout=T).json()
    assert info["ativo"] is True and info["uso"]["limite"] == 5 and info["uso"]["restante"] == 5, info.get("uso")
    u = requests.post(f"{API}/servicos/relatorio-caso/usar-ilimitado", headers=h, timeout=T)
    assert u.status_code == 200 and u.json()["restante"] == 4, u.text[:300]
    again = requests.post(f"{API}/servicos/relatorio-caso/usar-ilimitado", headers=h, timeout=T)
    assert again.json()["restante"] == 4, "repetir o mesmo serviço no mês não deve gastar outro crédito"
    calc = requests.post(f"{API}/servicos/planejamento-empresario/usar-ilimitado", headers=h, timeout=T)
    assert calc.status_code == 200 and calc.json()["restante"] == 4, calc.text[:300]
    for s in IA_PF[1:5]:
        x = requests.post(f"{API}/servicos/{s}/usar-ilimitado", headers=h, timeout=T)
        assert x.status_code == 200, (s, x.text[:200])
    assert x.json()["restante"] == 0
    z = requests.post(f"{API}/servicos/preparacao-pericia/usar-ilimitado", headers=h, timeout=T)
    assert z.status_code == 402 and z.json()["detail"] == "limite_uso_mes", z.text[:200]


def test_pf_assinatura_ja_ativa_e_pacote_invalido(assinante):
    h = H(assinante["tok"])
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"plano": "ilim_consumidor", "ciclo": "mensal"}, headers=h, timeout=T)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SV-02"
    p = requests.post(f"{API}/consumidor/ilimitado/creditos", json={"creditos": 7}, headers=h, timeout=T)
    assert p.status_code == 400 and p.json()["detail"] == "pacote_invalido"


@pytest.mark.skip(reason="modelo antigo (pacote de usos/créditos): substituído pela franquia e excedente da especificação v1.0")
def test_admin_assinatura_e_pacote(adm):
    """Conta interna (isenta): assinatura e pacote de 5 créditos sem cobrança real."""
    h, ids = H(adm["tok"]), []
    try:
        r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"plano": "ilim_consumidor_inter", "ciclo": "anual"}, headers=h, timeout=T)
        assert r.status_code == 200 and r.json()["status"] == "pago", r.text[:300]
        ids.append(r.json()["pedido_id"])
        assert r.json()["centavos"] == 143904, r.json()["centavos"]
        p = requests.post(f"{API}/consumidor/ilimitado/creditos", json={"creditos": 5}, headers=h, timeout=T)
        assert p.status_code == 200 and p.json()["centavos"] == 4990, p.text[:300]
        ids.append(p.json()["pedido_id"])
        bad = requests.post(f"{API}/consumidor/ilimitado/creditos", json={"creditos": 7}, headers=h, timeout=T)
        assert bad.status_code == 400
        uso = requests.get(f"{API}/consumidor/ilimitado", headers=h, timeout=T).json()["uso"]
        assert uso["limite"] == 15 and uso["extras"] == 5, uso
    finally:
        seed.db.servico_pedidos.delete_many({"pedido_id": {"$in": ids}, "user_id": adm["uid"]})


# ---------------- escritório com assinatura
@pytest.fixture(scope="module")
def esc():
    uid, tok = seed.criar_usuario("TEST_ Iter202 escritorio")
    r = requests.post(f"{API}/offices", json={"name": "TEST_ Iter202 escritorio", "kind": "escritorio"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$unset": {"cpf": ""}})
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_escritorio_inter",
                                                                    "periodicidade": "mensal", "pago_ate": datetime.now(UTC) + timedelta(days=20), "bloqueado": False}}, upsert=True)
    yield {"uid": uid, "tok": tok, "oid": oid}
    seed.db.office_ai_history.delete_many({"office_id": oid})
    seed.apagar(uid, [oid])


@pytest.mark.skip(reason="modelo antigo (pacote de usos/créditos): substituído pela franquia e excedente da especificação v1.0")
def test_office_ia_1_motor_0(esc):
    h = H(esc["tok"])
    u = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": f"u_{uuid.uuid4().hex}"}, headers=h, timeout=T)
    assert u.status_code == 200 and u.json()["consumo"]["status"] == "ilimitado", u.text[:300]
    pg = requests.get(f"{API}/espaco/servico/leitura-cnis/pagina", headers=h, timeout=T).json()
    assert pg["usos_mes"] == 1 and pg["limite_mes"] == 10 and pg["creditos"] == 1, (pg["usos_mes"], pg["limite_mes"], pg["creditos"])
    m = requests.post(f"{API}/espaco/servico/simulacao-aposentadoria/usar", json={"key": f"m_{uuid.uuid4().hex}"}, headers=h, timeout=T)
    assert m.status_code == 200, m.text[:300]
    print("MOTOR", m.json()["consumo"])
    pg2 = requests.get(f"{API}/espaco/servico/simulacao-aposentadoria/pagina", headers=h, timeout=T).json()
    assert pg2["usos_mes"] == 1 and pg2["creditos"] == 0, (pg2["usos_mes"], pg2["creditos"])


@pytest.mark.skip(reason="modelo antigo (pacote de usos/créditos): substituído pela franquia e excedente da especificação v1.0")
def test_office_pacote_usos_preco_igual(esc):
    """Pacote de 5 créditos deve custar R$ 49,90 em qualquer plano (Intermediário aqui)."""
    r = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 5}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text[:300]
    o = r.json()
    it = next(i for i in o.get("itens") or o.get("order", {}).get("itens", []) if i["tipo"] == "pacote_usos")
    assert it["valor"] == 49.9, f"pacote de 5 créditos no Intermediário cobrado R$ {it['valor']} (esperado 49,90)"


# ---------------- contábil com assinatura: motor de cálculo não gasta crédito; sem assinatura o motor exige plano
ENQ = {"empresa": "TEST_ Consultoria 202", "atividade": "servico_fator_r", "regime_atual": "simples", "anexo_declarado": "V", "aliquota_aplicada": 15.5,
       "receita_12m": 600000, "folha_12m": 100000, "iss_municipal": 5,
       "linhas": [{"numero": "101", "descricao": "Consultoria", "valor": 30000, "aliquota": 2.5}]}


@pytest.fixture(scope="module")
def cont():
    uid, tok = seed.criar_usuario("TEST_ Iter202 contabil")
    r = requests.post(f"{API}/offices", json={"name": "TEST_ Iter202 contabil", "kind": "contabil"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$unset": {"cpf": ""}})
    yield {"uid": uid, "tok": tok, "oid": oid}
    seed.db.motor_resultados.delete_many({"office_id": oid})
    seed.apagar(uid, [oid])


def test_contabil_motor_sem_assinatura_e_com(cont):
    h = H(cont["tok"])
    sem = requests.post(f"{API}/office/motores/conferencia-enquadramento", json={"dados": ENQ}, headers=h, timeout=T)
    print("SEM PLANO", sem.status_code, sem.text[:200])
    assert sem.status_code in (402, 403), f"motor sem assinatura deveria exigir plano: {sem.status_code}"
    seed.db.subscriptions.update_one({"office_id": cont["oid"]}, {"$set": {"office_id": cont["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_contador",
                                                                            "periodicidade": "mensal", "pago_ate": datetime.now(UTC) + timedelta(days=20), "bloqueado": False}}, upsert=True)
    com = requests.post(f"{API}/office/motores/conferencia-enquadramento", json={"dados": ENQ}, headers=h, timeout=T)
    assert com.status_code == 200, com.text[:300]
    print("CONSUMO", com.json().get("consumo"))
    pg = requests.get(f"{API}/espaco/servico/conferencia-enquadramento/pagina", headers=h, timeout=T).json()
    assert pg.get("usos_mes") == 0, f"motor gastou crédito: usos_mes={pg.get('usos_mes')}"
