"""Iter169: planos Recorrentes (v9), teste grátis por perfil, assinatura ilimitada, bloqueio por inadimplência e página web."""
import os
import sys
import uuid
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = BASE + "/api"
T = 30


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def espacos():
    """Um TEST_ dono por perfil, cada um com o seu espaço criado pela API."""
    out = {}
    for kind in ("escritorio", "contabil", "empresa"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter169 {kind}")
        r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter169 {kind}", "kind": kind}, headers=H(tok), timeout=T)
        assert r.status_code == 200, r.text
        out[kind] = {"uid": uid, "tok": tok, "oid": r.json()["office_id"]}
    yield out
    for v in out.values():
        seed.apagar(v["uid"], [v["oid"]])


# ---------------- cobranca.py: preços v9
def test_precos_ilimitados():
    """v3 (dez/2026): todos os perfis com Básico 49,90, Intermediário 149,90 e Pró 229,90; Pró inclui marca própria e peças."""
    import cobranca as c
    for b in ("ilim_escritorio", "ilim_contador", "ilim_empresa", "ilim_consumidor"):
        assert [c.tabela_mensal(b + s) for s in ("", "_inter", "_pro")] == [49.9, 149.9, 229.9]
        assert [c.preco_ciclo(b + s, "anual")["total"] for s in ("", "_inter", "_pro")] == [479.04, 1439.04, 2207.04]
        assert c.LIMITE_MES[b + "_inter"] == 3 * c.LIMITE_MES[b] and c.LIMITE_MES[b + "_pro"] == 5 * c.LIMITE_MES[b]
    assert c.ILIMITADOS["ilim_advogado"]["legado"] and c.plano_renovacao("ilim_advogado") == "ilim_escritorio"
    assert {i["codigo"] for i in c.montar_itens("ilim_escritorio_pro", "mensal", True, False, 0, 0, False, True)} == {"ilim_escritorio_pro"}
    assert c.TAXAS["marca_propria"][1] == 149.0 and c.TOLERANCIA_DIAS_UTEIS == 5


# ---------------- GET /api/catalogo por perfil
@pytest.mark.parametrize("perfil,teste,planos", [("escritorio", "leitura-cnis", {"ilim_escritorio", "ilim_escritorio_inter", "ilim_escritorio_pro"}),
                                                  ("contabil", "conferencia-evento-folha", {"ilim_contador", "ilim_contador_inter", "ilim_contador_pro"}),
                                                  ("empresa", "auditoria-exposicao", {"ilim_empresa", "ilim_empresa_inter", "ilim_empresa_pro"})])
def test_catalogo_planos_teste(perfil, teste, planos):
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=T)
    assert r.status_code == 200
    d = r.json()
    assert d["teste_gratis"] == teste
    pl = d["planos"]
    lst = pl if isinstance(pl, list) else pl.get("ilimitados") or pl.get("planos") or []
    assert {p["plano"] for p in lst} == planos, pl
    assert all(len(p["ciclos"]) == 4 for p in lst)


# ---------------- GET /api/office/billing
def test_billing_catalogo_filtrado(espacos):
    for kind, esperados in (("escritorio", {"ilim_escritorio", "ilim_escritorio_inter", "ilim_escritorio_pro"}), ("contabil", {"ilim_contador", "ilim_contador_inter", "ilim_contador_pro"}), ("empresa", {"ilim_empresa", "ilim_empresa_inter", "ilim_empresa_pro"})):
        r = requests.get(f"{API}/office/billing", headers=H(espacos[kind]["tok"]), timeout=T)
        assert r.status_code == 200, r.text
        cat = r.json()["catalogo"]
        assert {p["plano"] for p in cat["ilimitados"]} == esperados
        assert cat["marca_propria"] == 149.0 and cat["tolerancia_dias_uteis"] == 5


def test_espaco_novo_sem_10_creditos(espacos):
    r = requests.get(f"{API}/office/billing", headers=H(espacos["contabil"]["tok"]), timeout=T)
    assert r.json()["saldo"]["total"] == 0
    assert seed.db.credit_grants.count_documents({"office_id": espacos["contabil"]["oid"], "tipo": "boas_vindas"}) == 0


# ---------------- POST /api/office/billing/orders: validações
@pytest.mark.parametrize("body,detail", [({"plano": "escritorio"}, "plano_fora_de_venda"), ({"plano": "pro"}, "plano_fora_de_venda"),
                                         ({"plano": "ilim_contador"}, "plano_fora_de_venda"), ({"pacote_creditos": 50}, "pacote_fora_de_venda")])
def test_pedido_recusas(espacos, body, detail):
    r = requests.post(f"{API}/office/billing/orders", json=body, headers=H(espacos["escritorio"]["tok"]), timeout=T)
    assert r.status_code == 400, f"{r.status_code} {r.text}"
    assert r.json()["detail"] == detail


def test_pedido_periodicidade_invalida(espacos):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "bienal"}, headers=H(espacos["escritorio"]["tok"]), timeout=T)
    assert r.status_code == 400, f"{r.status_code} {r.text}"


def test_pedido_ilimitado_trimestral(espacos):
    """Não usa CPF do dono para cobrança real? O dono tem CPF: _office_order_criar tenta Asaas; o pedido fica aguardando_pagamento."""
    seed.db.users.update_one({"user_id": espacos["escritorio"]["uid"]}, {"$unset": {"cpf": ""}})  # sem CPF: não cria cobrança real no Asaas
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "trimestral", "assentos_extra": 1, "marca_propria": True},
                      headers=H(espacos["escritorio"]["tok"]), timeout=T)
    assert r.status_code == 200, f"{r.status_code} {r.text}"
    o = r.json()
    vals = {i["codigo"]: i["valor"] for i in o["itens"]}
    assert vals == {"ilim_escritorio": round(44.91 * 3, 2), "marca_propria": 149.0, "assento": 49.9}, o["itens"]
    assert o["total"] == round(44.91 * 3 + 149 + 49.9, 2)
    espacos["escritorio"]["order"] = o["order_id"]


# ---------------- Teste grátis
def test_teste_gratis_uma_vez(espacos):
    e = espacos["contabil"]
    r = requests.get(f"{API}/espaco/teste-gratis", headers=H(e["tok"]), timeout=T)
    assert r.status_code == 200 and r.json()["disponivel"] is True and r.json()["slug"] == "conferencia-evento-folha"
    p = requests.get(f"{API}/espaco/servico/conferencia-evento-folha/pagina", headers=H(e["tok"]), timeout=T).json()
    assert p["teste_gratis"] is True and p["bloqueado"] is False and p["ilimitado"] is False
    u0 = requests.post(f"{API}/espaco/servico/conferencia-evento-folha/usar", json={"key": f"t0_{uuid.uuid4().hex}"}, headers=H(e["tok"]), timeout=T)
    assert u0.json()["consumo"]["status"] == "na_ferramenta"  # serviço de motor: o custo sai no resultado (consume)
    r1 = requests.post(f"{API}/office/billing/consume", json={"key": f"t1_{uuid.uuid4().hex}", "servico": "conferencia-evento-folha"}, headers=H(e["tok"]), timeout=T)
    assert r1.status_code == 200, r1.text
    assert r1.json()["status"] == "teste_gratis" and r1.json()["creditos"] == 0
    assert requests.get(f"{API}/espaco/teste-gratis", headers=H(e["tok"]), timeout=T).json()["disponivel"] is False
    r2 = requests.post(f"{API}/office/billing/consume", json={"key": f"t2_{uuid.uuid4().hex}", "servico": "conferencia-evento-folha"}, headers=H(e["tok"]), timeout=T)
    assert r2.status_code == 402 and r2.json()["detail"] == "saldo_insuficiente", r2.text


def test_teste_gratis_escritorio_leitura_cnis(espacos):
    e = espacos["escritorio"]
    r = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": f"t1_{uuid.uuid4().hex}"}, headers=H(e["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    assert r.json()["consumo"]["status"] == "teste_gratis", r.json()


# ---------------- Ilimitado ativo (baixa manual de admin)
def test_ilimitado_ativo(espacos, admin_tok):
    e = espacos["escritorio"]
    if not e.get("order"):
        pytest.skip("pedido ilimitado não foi criado")
    r = requests.post(f"{API}/admin/billing/orders/{e['order']}/paid", headers=H(admin_tok), timeout=T)
    assert r.status_code == 200, r.text
    sub = seed.db.subscriptions.find_one({"office_id": e["oid"]}, {"_id": 0})
    assert sub["ilimitado"] is True and sub["plano"] == "ilim_escritorio" and sub["assentos_extra"] == 1 and sub["marca_propria"] is True
    u = requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": f"il_{uuid.uuid4().hex}"}, headers=H(e["tok"]), timeout=T)
    assert u.status_code == 200 and u.json()["consumo"]["status"] == "ilimitado", u.text
    p = requests.get(f"{API}/office/processos", headers=H(e["tok"]), timeout=T).json()
    assert p["ilimitado"] is True
    s = requests.get(f"{API}/office/seats", headers=H(e["tok"]), timeout=T).json()
    assert s["limite"] == 2 and s["preco_assento_extra"] == 49.9, s
    pg = requests.get(f"{API}/espaco/servico/leitura-cnis/pagina", headers=H(e["tok"]), timeout=T).json()
    assert pg["ilimitado"] is True


# ---------------- Bloqueio por inadimplência
def test_bloqueio(espacos):
    e = espacos["empresa"]
    seed.db.subscriptions.update_one({"office_id": e["oid"]}, {"$set": {"office_id": e["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_empresa", "bloqueado": True}}, upsert=True)
    from server import FERRAMENTA_SLUG
    tools = {v for d in FERRAMENTA_SLUG.values() for v in d.values()}
    itens = requests.get(f"{API}/catalogo", params={"perfil": "empresa"}, timeout=T).json()["itens"]
    slug = next(i["slug"] for i in itens if i["slug"] not in tools and i.get("creditos"))
    print("slug sem ferramenta:", slug)
    u = requests.post(f"{API}/espaco/servico/{slug}/usar", json={"key": f"bl_{uuid.uuid4().hex}"}, headers=H(e["tok"]), timeout=T)
    assert u.status_code == 402 and u.json()["detail"] == "bloqueio_inadimplencia", u.text
    c = requests.post(f"{API}/office/billing/consume", json={"key": f"bl_{uuid.uuid4().hex}", "servico": "auditoria-exposicao"}, headers=H(e["tok"]), timeout=T)
    assert c.status_code == 402 and c.json()["detail"] == "bloqueio_inadimplencia", c.text
    for path in ("/office/billing", "/espaco/teste-gratis", "/office/processos", "/espaco/servico/auditoria-exposicao/pagina"):
        g = requests.get(f"{API}{path}", headers=H(e["tok"]), timeout=T)
        assert g.status_code == 200, f"{path} {g.status_code}"
    assert requests.get(f"{API}/espaco/servico/auditoria-exposicao/pagina", headers=H(e["tok"]), timeout=T).json()["bloqueado"] is True


# ---------------- Página web
def test_conheca():
    r = requests.get(f"{API}/conheca", timeout=T)
    assert r.status_code == 200
    h = r.text
    assert "{{" not in h
    assert 'href="#servicos"' in h or "href='#servicos'" in h
    assert 'href="#planos"' in h or "href='#planos'" in h
    for n in ("Assinatura Básico", "Assinatura Intermediário", "Assinatura Pró", "Trimestral", "Semestral", "Anual"):
        assert n in h, n
    assert "R$ 49,90" in h and "R$ 149,90" in h and "R$ 229,90" in h
    assert "R$ 280,21" not in h and "R$ 519,79" not in h and "Recorrente" not in h


# ---------------- Usuário adicional comprado depois (sem plano no pedido) deve aumentar o limite de assentos
def test_assento_avulso_depois(espacos, admin_tok):
    e = espacos["escritorio"]
    if not e.get("order"):
        pytest.skip("sem ilimitado ativo")
    r = requests.post(f"{API}/office/billing/orders", json={"assentos_extra": 1}, headers=H(e["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    assert [i["valor"] for i in r.json()["itens"]] == [49.9]
    assert requests.post(f"{API}/admin/billing/orders/{r.json()['order_id']}/paid", headers=H(admin_tok), timeout=T).status_code == 200
    s = requests.get(f"{API}/office/seats", headers=H(e["tok"]), timeout=T).json()
    assert s["limite"] == 3, f"limite continua {s['limite']} após comprar +1 usuário"
