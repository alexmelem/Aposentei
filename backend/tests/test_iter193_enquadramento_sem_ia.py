"""Iter193: motor conferencia-enquadramento (contábil/empresa), planejamento sem perguntas de tempo especial (linhas CNIS/CTPS com PPP),
serviços sem IA liberados na assinatura (SEM_IA, consumir custo 0, _cobrar_leitura_ia 1 crédito sem repetir, _pf_creditos).
Só dados TEST_, apagados por id. Não cria cobrança real. Rode com -n 0."""
import asyncio
import os
import sys
import uuid
from datetime import date, datetime, timezone

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402
import server as S  # noqa: E402
import catalogo as CAT  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
LOOP = asyncio.new_event_loop()
SUF = uuid.uuid4().hex[:6]
E = {}
C = {"users": [], "offices": [], "rids": [], "fake_offices": [], "pf_uids": []}
HOJE = date.today()
ENQ = {"empresa": "TEST_ Consultoria 193", "atividade": "servico_fator_r", "regime_atual": "simples", "anexo_declarado": "V", "aliquota_aplicada": 15.5,
       "receita_12m": 600000, "folha_12m": 100000, "iss_municipal": 5,
       "linhas": [{"numero": "101", "descricao": "Consultoria", "valor": 30000, "aliquota": 2.5}, {"numero": "102", "descricao": "Consultoria", "valor": 20000, "aliquota": 3.5}]}
PLAN = {"cliente": "TEST_ Empresario 193", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim"}
LINHA_ESP = {"empresa": "TEST_ Metalurgica", "inicio": "1995-01-01", "fim": "2015-12-31", "funcao": "soldador", "especial": "sim"}


def run(c):
    return LOOP.run_until_complete(c)


def textos(r):
    return " | ".join(a["texto"] for a in r["achados"])


def bloco(r, titulo):
    return next((b for b in r.get("blocos") or [] if b["titulo"] == titulo), None)


def conta(nome):
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for k in (10, 11):
        n.append(sum(a * b for a, b in zip(n, range(k, 1, -1))) * 10 % 11 % 10)
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": "".join(map(str, n)), "nome": f"TEST It193 {nome}", "pin": "482913",
                                                           "email": f"test_it193_{nome}_{SUF}@exemplo.com", "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    C["users"].append(r.json()["user"]["user_id"])
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["adm_uid"] = r.json()["user"]["user_id"]
    for k in ("contabil", "empresa"):
        h = conta(f"dono_{k}")
        body = {"name": f"TEST It193 {k} {SUF}", "kind": k, **({"cnpj": "11222333000181"} if k == "empresa" else {})}
        r = requests.post(f"{BASE}/offices", json=body, headers=h, timeout=30)
        if r.status_code != 200:
            print("OFFICE FAIL", k, r.status_code, r.text)
            continue
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test193_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 400, "bonus": 0, "quantidade": 400,
                                     "valor_pago": 0.0, "origem": "TEST_it193", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.lembretes_planejamento.delete_many({"user_id": E["adm_uid"], "office_id": None, "cliente": PLAN["cliente"]})
    for oid in C["offices"] + C["fake_offices"]:
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites", "teste_gratis"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    LOOP.close()


# ---- Catálogo
def test_catalogo_contabil_empresa_tem_enquadramento():
    for p in ("contabil", "empresa"):
        j = requests.get(f"{BASE}/catalogo", params={"perfil": p}, timeout=30).json()
        assert any(i["slug"] == "conferencia-enquadramento" for i in j["itens"]), p
        if p == "contabil":
            g = next((g for g in j["grupos"] if (g.get("grupo") or g.get("titulo")) == "Imposto e contribuição"), None)
            assert g, j["grupos"]
            assert "conferencia-enquadramento" in str(g), g


def test_catalogo_valido_e_usa_ia():
    assert CAT.validar(S._cob.CATALOGO) == []
    falt = [(k, i["slug"]) for k, l in S._cob.CATALOGO.items() for i in l if "usa_ia" not in i]
    assert not falt, falt
    for k, l in S._cob.CATALOGO.items():
        for i in l:
            if i["slug"] in M.MOTOR_DE or i["slug"].startswith("simulacao"):
                assert i["usa_ia"] is False, (k, i["slug"])
    assert any(i["usa_ia"] for l in S._cob.CATALOGO.values() for i in l if i["slug"] == "leitura-cnis")


# ---- Motor enquadramento
def test_esquema_enquadramento():
    r = requests.get(f"{BASE}/motores/conferencia-enquadramento/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    ids = [c["id"] for c in j["campos"]]
    for f in ("atividade", "regime_atual", "receita_12m", "folha_12m", "aliquota_aplicada", "anexo_declarado"):
        assert f in ids, f
    assert [c["id"] for c in j["tabela"]] == ["numero", "data", "descricao", "valor", "aliquota"]
    nomes = " ".join(d["nome"] for d in j["documentos"])
    assert "Notas fiscais" in nomes and "PGDAS-D" in nomes and "Cartão CNPJ" in nomes, nomes


def test_motor_fator_r_via_office_contabil():
    if "contabil" not in E:
        pytest.fail("office contábil não criado")
    h, _ = E["contabil"]
    r = requests.post(f"{BASE}/office/motores/conferencia-enquadramento", json={"dados": ENQ}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    E["rid_enq"] = j["rid"]
    t = textos(j)
    print("ACHADOS", t)
    assert "Anexo V" in t and "17,85%" in t and "paga a menos" in t, t
    assert "16,67%" in t and "Faltam" in t, t
    assert "ISS diferente da esperada no Simples (3,39%)" in t, t
    for b in ("Comparação dos regimes (12 meses)", "Como pagar menos, dentro da lei", "Enquadramento conferido"):
        assert bloco(j, b), b
    onde = [p["onde"] for p in j["roteiro"]]
    for o in ("Cartão CNPJ", "PGDAS-D", "Emissor de notas", "Folha e pró-labore", "Correção", "Todo mês"):
        assert o in onde, (o, onde)
    print("CONSUMO", j.get("consumo"))


def test_pdf_enquadramento():
    if "rid_enq" not in E:
        pytest.skip("sem rid")
    h, _ = E["contabil"]
    p = requests.get(f"{BASE}/office/motores/resultado/{E['rid_enq']}/pdf", headers=h, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF" and len(p.content) > 2000, p.status_code


def test_motor_empresa_office():
    if "empresa" not in E:
        pytest.fail("office empresa não criado")
    h, _ = E["empresa"]
    r = requests.post(f"{BASE}/office/motores/conferencia-enquadramento", json={"dados": ENQ}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])


def test_comercio_monofasico():
    d = {"atividade": "comercio", "regime_atual": "simples", "receita_12m": 1000000, "folha_12m": 50000, "receita_monofasica_pct": 40, "icms_efetivo": 4}
    r = M.rodar("enquadramento", d, HOJE)
    rot = [x["rotulo"] for x in bloco(r, "Como pagar menos, dentro da lei")["itens"]]
    assert "Produto monofásico ou com ICMS-ST" in rot, rot
    sem = M.rodar("enquadramento", {**d, "receita_monofasica_pct": 0}, HOJE)
    v = lambda x: next(l for l in x["tabela"]["linhas"] if l[0] == "Simples Nacional")[1]
    assert v(r) != v(sem), (v(r), v(sem))
    assert "Fator R" not in [x[0] for x in []]


def test_presumido_e_acima_limite():
    r = M.rodar("enquadramento", {"atividade": "servico_iii", "regime_atual": "presumido", "receita_12m": 900000, "folha_12m": 200000}, HOJE)
    assert any("(atual)" in x["rotulo"] and "Lucro Presumido" in x["rotulo"] for x in bloco(r, "Comparação dos regimes (12 meses)")["itens"])
    r2 = M.rodar("enquadramento", {"atividade": "servico_iii", "regime_atual": "simples", "receita_12m": 5000000, "folha_12m": 1000000}, HOJE)
    assert "fora do limite do Simples" in textos(r2), textos(r2)
    regs = [l[0] for l in r2["tabela"]["linhas"]]
    assert "Simples Nacional" not in regs, regs


def test_enquadramento_entrada_invalida():
    r = requests.post(f"{BASE}/office/motores/conferencia-enquadramento", json={"dados": {"atividade": "x"}}, headers=E["contabil"][0], timeout=30)
    assert r.status_code in (400, 422), r.text


# ---- Planejamento
def test_esquema_planejamento():
    r = requests.get(f"{BASE}/motores/planejamento-empresario/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    ids = [c["id"] for c in j["campos"]]
    for x in ("especial", "especial_anos", "grau_especial", "especial_funcao"):
        assert x not in ids, x
    simp = next(c for c in j["campos"] if c["id"] == "simples")
    assert [o["v"] for o in simp["opcoes"]] == ["sim", "anexo4", "nao", "nao_sei"], simp
    ppp = next((c for c in j.get("tabela") or [] if c["id"] == "ppp"), None)
    assert ppp and [o["v"] for o in ppp["opcoes"]] == ["enviar", "sem"], j.get("tabela")
    nomes = " ".join(d["nome"] for d in j["documentos"]).lower()
    assert "cnis" in nomes and "carteira" in nomes, nomes
    assert "especial" in M.prompt_leitura("planejamento").lower() and "função" in M.prompt_leitura("planejamento").lower()


def test_planejamento_sem_ppp_e_com_ppp():
    base = M.rodar("planejamento", PLAN, HOJE)
    sem = M.rodar("planejamento", {**PLAN, "linhas": [{**LINHA_ESP, "ppp": "sem"}]}, HOJE)
    com = M.rodar("planejamento", {**PLAN, "linhas": [{**LINHA_ESP, "ppp": "enviar"}]}, HOJE)
    ap = lambda r: next(x[1] if isinstance(x, (list, tuple)) else x["valor"] for x in r["resumo"] if (x[0] if isinstance(x, (list, tuple)) else x["rotulo"]) == "Aposenta em")
    print("APOSENTA", ap(base), ap(sem), ap(com))
    assert "o tempo de trabalho com risco à saúde não foi conferido" in textos(sem), textos(sem)
    assert "Ressalva" not in textos(com)
    assert ap(sem) == ap(base), (ap(sem), ap(base))
    assert ap(com) != ap(base), (ap(com), ap(base))
    b = bloco(sem, "Com e sem o tempo de trabalho com risco")
    assert b and len(b["itens"]) == 2 and "não analisado (sem PPP)" in b["itens"][1]["valor"], b
    assert bloco(com, "Com e sem o tempo de trabalho com risco")


def test_planejamento_nao_sei_alerta():
    r = M.rodar("planejamento", {**PLAN, "simples": "nao_sei"}, HOJE)
    assert "não sabe se a empresa está no Simples" in textos(r)


def test_planejamento_api_admin():
    r = requests.post(f"{BASE}/motores/planejamento-empresario", headers=E["adm"], json={"dados": {**PLAN, "linhas": [{**LINHA_ESP, "ppp": "sem"}]}}, timeout=60)
    assert r.status_code == 200, r.text
    if r.json().get("rid"):
        C["rids"].append(r.json()["rid"])
    assert "Ressalva" in textos(r.json())


# ---- Uso de IA na assinatura
def _fake_office(plano="ilim_escritorio"):
    oid = f"TEST_off193_{uuid.uuid4().hex[:8]}"
    C["fake_offices"].append(oid)
    DB.subscriptions.insert_one({"office_id": oid, "sub_id": f"TEST_sub_{oid}", "ilimitado": True, "status": "ativa", "plano": plano})
    return oid


def test_consumir_sem_ia_custo_zero():
    oid = _fake_office()
    u0 = run(S._cob.creditos_usados_mes(S.db, oid))
    c = run(S._cob.consumir(S.db, oid, f"TEST_k_{uuid.uuid4().hex[:6]}", "planejamento-empresario", perfil="escritorio"))
    assert c["status"] == "ilimitado", c
    doc = DB.consumos.find_one({"office_id": oid, "servico": "planejamento-empresario"})
    assert doc["custo_normal"] == 0, doc
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == u0
    run(S._cob.consumir(S.db, oid, f"TEST_k_{uuid.uuid4().hex[:6]}", "leitura-cnis", perfil="escritorio"))
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == u0 + S._cob.custo("leitura-cnis", perfil="escritorio")


def test_cobrar_leitura_ia_um_credito_sem_repetir():
    oid = _fake_office()
    fs = [(b"TEST_arquivo_" + uuid.uuid4().hex.encode(), "image/png")]
    run(S._cobrar_leitura_ia({"office_id": oid}, "conferencia-enquadramento", fs))
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == 1
    run(S._cobrar_leitura_ia({"office_id": oid}, "conferencia-enquadramento", fs))
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == 1
    run(S._cobrar_leitura_ia({"office_id": oid}, "conferencia-enquadramento", [(b"TEST_outro_" + uuid.uuid4().hex.encode(), "image/png")]))
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == 2


def test_pf_creditos_motor_zero():
    it = next(i for i in S._cob.CATALOGO["consumidor"] if i["slug"] == "planejamento-empresario")
    assert S._pf_creditos(it) == 0
    nao = next(i for i in S._cob.CATALOGO["consumidor"] if i["slug"] not in S._cob.SEM_IA and (i.get("preco_centavos") or i.get("preco_mensal_centavos")))
    assert S._pf_creditos(nao) > 0, nao["slug"]


def test_office_motor_assinatura_custo_zero():
    """Office contábil TEST_ com assinatura ilimitada (doc TEST_, sem cobrança real): motor não soma em creditos_usados_mes."""
    if "contabil" not in E:
        pytest.fail("office contábil não criado")
    h, oid = E["contabil"]
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "plano": "ilim_contador", "sub_id": f"TEST_sub_{oid}"}}, upsert=True)
    u0 = run(S._cob.creditos_usados_mes(S.db, oid))
    r = requests.post(f"{BASE}/office/motores/conferencia-enquadramento", json={"dados": {**ENQ, "empresa": "TEST_ assinatura"}}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    print("CONSUMO_ASSIN", r.json().get("consumo"))
    assert r.json()["consumo"]["status"] in ("ilimitado",), r.json()["consumo"]
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == u0
