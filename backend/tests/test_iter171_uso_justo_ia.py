"""Iter171: uso justo nos Ilimitados (limite mensal de usos com IA, pacotes de usos), adicional de IA (conversa) e limite do Ilimitado do consumidor."""
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

UTC = timezone.utc
BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = BASE + "/api"
T = 60


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return r.json()["session_token"]


def _espaco(kind):
    uid, tok = seed.criar_usuario(f"TEST_ Iter171 {kind}")
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter171 {kind}", "kind": kind}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    seed.db.users.update_one({"user_id": uid}, {"$unset": {"cpf": ""}})  # sem CPF: pedido não chama o Asaas
    return {"uid": uid, "tok": tok, "oid": r.json()["office_id"]}


@pytest.fixture(scope="module")
def esc():
    e = _espaco("escritorio")
    yield e
    seed.db.office_ai_history.delete_many({"office_id": e["oid"]})
    seed.apagar(e["uid"], [e["oid"]])


@pytest.fixture(scope="module")
def cont():
    e = _espaco("contabil")
    yield e
    seed.apagar(e["uid"], [e["oid"]])


def _sub(oid, plano, extra=None):
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": plano, "periodicidade": "mensal",
                                                                    "pago_ate": datetime.now(UTC) + timedelta(days=20), "bloqueado": False, **(extra or {})}}, upsert=True)


# ---------------- catálogo: limite, preço por uso, pacotes
@pytest.mark.parametrize("perfil,esperado", [("escritorio", {"ilim_advogado": (30, 9.34), "ilim_escritorio": (75, 6.93)}),
                                             ("contabil", {"ilim_contador": (40, 8.57)}), ("empresa", {"ilim_empresa": (50, 8.94)})])
def test_catalogo_limites(perfil, esperado):
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=T)
    assert r.status_code == 200
    pl = r.json()["planos"]
    lst = pl if isinstance(pl, list) else pl.get("ilimitados") or pl.get("planos") or []
    for p in lst:
        lim, pu = esperado[p["plano"]]
        assert p["limite_mes"] == lim and p["preco_uso"] == pu, p
        assert [(x["usos"], x["valor"]) for x in p["pacotes_uso"]] == [(n, round(n * pu, 2)) for n in (10, 25, 50)]


# ---------------- limite mensal de uso no ilimitado profissional
def test_limite_uso_profissional(esc):
    _sub(esc["oid"], "ilim_advogado")
    k = f"u_{uuid.uuid4().hex}"
    u = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": k}, headers=H(esc["tok"]), timeout=T)
    assert u.status_code == 200 and u.json()["consumo"]["status"] == "ilimitado", u.text
    rep = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": k}, headers=H(esc["tok"]), timeout=T)
    assert rep.status_code == 200 and rep.json()["consumo"]["repetido"] is True, rep.text
    uso = requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()
    assert uso["plano"] == "ilim_advogado" and uso["limite"] == 30 and uso["usados"] == 1 and uso["preco_uso"] == 9.34, uso
    assert uso["ia"]["ativa"] is False and uso["ia"]["preco"] == 129 and len(uso["pacotes"]) == 3
    # semeia até o limite (30)
    seed.db.consumos.insert_many([{"office_id": esc["oid"], "key": f"TEST_seed_{uuid.uuid4().hex}", "servico": "leitura-cnis", "creditos": 0,
                                   "status": "ilimitado", "at": datetime.now(UTC)} for _ in range(29)])
    assert requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()["usados"] == 30
    x = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": f"x_{uuid.uuid4().hex}"}, headers=H(esc["tok"]), timeout=T)
    assert x.status_code == 402 and x.json()["detail"] == "limite_uso_mes", f"esperado 402 limite_uso_mes, veio {x.status_code} {x.text[:200]}"


def test_usos_extras(esc):
    _sub(esc["oid"], "ilim_advogado", {"usos_extras": 2})
    x = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": f"e_{uuid.uuid4().hex}"}, headers=H(esc["tok"]), timeout=T)
    assert x.status_code == 200 and x.json()["consumo"]["status"] == "ilimitado_extra", x.text[:300]
    assert requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()["extras"] == 1


# ---------------- pacote de usos adicionais
def test_pacote_usos(esc, cont, admin_tok):
    _sub(esc["oid"], "ilim_advogado", {"usos_extras": 0})
    bad = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 7}, headers=H(esc["tok"]), timeout=T)
    assert bad.status_code == 400 and bad.json()["detail"] == "pacote_usos_invalido", bad.text
    sem = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 10}, headers=H(cont["tok"]), timeout=T)
    assert sem.status_code == 400 and sem.json()["detail"] == "pacote_usos_invalido", sem.text
    r = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 25}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    o = r.json()
    it = [i for i in o["itens"] if i["tipo"] == "pacote_usos"]
    assert it and it[0]["valor"] == 233.5 and it[0]["usos"] == 25 and o["total"] == 233.5, o
    p = requests.post(f"{API}/admin/billing/orders/{o['order_id']}/paid", headers=H(admin_tok), timeout=T)
    assert p.status_code == 200, p.text
    assert requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()["extras"] == 25
    sub = seed.db.subscriptions.find_one({"office_id": esc["oid"]})
    assert sub["plano"] == "ilim_advogado" and sub["ilimitado"] is True  # pacote não mexe no plano


# ---------------- adicional de IA (conversa)
def test_ia_adicional(esc, admin_tok):
    a = requests.post(f"{API}/office/ai/ask", json={"pergunta": "TEST_ oi"}, headers=H(esc["tok"]), timeout=T)
    assert a.status_code == 402 and a.json()["detail"] == "ia_nao_contratada", a.text
    r = requests.post(f"{API}/office/billing/orders", json={"ia": True}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    assert any(i["codigo"] == "ia" and i["valor"] == 129 for i in r.json()["itens"]), r.json()
    p = requests.post(f"{API}/admin/billing/orders/{r.json()['order_id']}/paid", headers=H(admin_tok), timeout=T)
    assert p.status_code == 200, p.text
    uso = requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()
    assert uso["ia"]["ativa"] is True and uso["ia"]["restante"] == 150, uso
    q = requests.post(f"{API}/office/ai/ask", json={"pergunta": "TEST_ Preciso analisar o CNIS de um cliente com vínculos faltando. Qual serviço uso?"},
                      headers=H(esc["tok"]), timeout=120)
    assert q.status_code == 200, q.text[:300]
    d = q.json()
    assert d["resposta"] and "[[servico:" not in d["resposta"], d
    assert isinstance(d["servicos"], list) and all({"slug", "nome"} <= set(s) for s in d["servicos"]), d
    print("servicos sugeridos:", d["servicos"])
    assert requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T).json()["ia"]["restante"] == 149
    h = requests.get(f"{API}/office/ai/history", headers=H(esc["tok"]), timeout=T).json()
    assert len(h["historico"]) >= 1 and h["franquia"]["restante"] == 149


# ---------------- consumidor: 5 serviços diferentes por mês
@pytest.fixture(scope="module")
def pf():
    uid, tok = seed.criar_usuario("TEST_ Iter171 PF")
    pid = f"sp_test_{uuid.uuid4().hex[:8]}"
    seed.db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "ilimitado-consumidor", "status": "pago", "centavos": 9990,
                                        "created_at": datetime.now(UTC), "paid_at": datetime.now(UTC), "pago_ate": datetime.now(UTC) + timedelta(days=20)})
    yield {"uid": uid, "tok": tok}
    seed.db.servico_pedidos.delete_many({"user_id": uid})
    seed.db.ilim_pf_usos.delete_many({"user_id": uid})
    for c in ("quizzes", "triages", "simulacoes", "pericias"):
        seed.db[c].delete_many({"user_id": uid})
    seed.apagar(uid, [])


def test_pf_limite(pf):
    tok = pf["tok"]
    pg = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=H(tok), timeout=T).json()
    assert pg["ilimitado_plano"] is True and pg["ilimitado_uso"]["limite"] == 5 and pg["ilimitado_uso"]["usados"] == 0 and pg["liberado"] is False, pg
    s0 = requests.post(f"{API}/simulacao/consumidor", json={"sexo": "F", "nascimento": "1968-03-10", "tc_anos": 28, "tc_ec_anos": 25}, headers=H(tok), timeout=T)
    assert s0.status_code == 402, f"rota paga sem liberar: {s0.status_code}"
    u = requests.post(f"{API}/servicos/simulacao-beneficio/usar-ilimitado", headers=H(tok), timeout=T)
    assert u.status_code == 200 and u.json()["usados"] == 1, u.text
    u2 = requests.post(f"{API}/servicos/simulacao-beneficio/usar-ilimitado", headers=H(tok), timeout=T)
    assert u2.status_code == 200 and u2.json()["usados"] == 1, u2.text
    pg = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=H(tok), timeout=T).json()
    assert pg["liberado"] is True and pg["ilimitado"] is True, pg
    s = requests.post(f"{API}/simulacao/consumidor", json={"sexo": "F", "nascimento": "1968-03-10", "tc_anos": 28, "tc_ec_anos": 25}, headers=H(tok), timeout=T)
    assert s.status_code != 402, s.text[:300]
    from server import _cat, _cob
    pagos = [i["slug"] for i in _cat.vitrine(_cob.CATALOGO) if (i.get("preco_centavos") or i.get("preco_mensal_centavos")) and i["slug"] not in ("simulacao-beneficio", "ilimitado-consumidor")]
    for sl in pagos[:4]:
        r = requests.post(f"{API}/servicos/{sl}/usar-ilimitado", headers=H(tok), timeout=T)
        assert r.status_code == 200, f"{sl} {r.text}"
    assert r.json()["usados"] == 5
    x = requests.post(f"{API}/servicos/{pagos[4]}/usar-ilimitado", headers=H(tok), timeout=T)
    assert x.status_code == 402 and x.json()["detail"] == "limite_uso_mes", x.text
    rep = requests.post(f"{API}/servicos/simulacao-beneficio/usar-ilimitado", headers=H(tok), timeout=T)
    assert rep.status_code == 200, rep.text  # já liberado continua liberado


# ---------------- página web
def test_conheca_uso_justo():
    r = requests.get(f"{API}/conheca", timeout=T)
    assert r.status_code == 200
    t = r.text
    assert "Acesso a qualquer serviço do perfil, sem cobrar por serviço" in t
    assert "usos com IA por mês" in t and "uso adicional R$" in t
    assert "129" in t
    for n in ("Até 30 usos", "Até 40 usos", "Até 50 usos", "Até 75 usos"):
        assert n in t, n
