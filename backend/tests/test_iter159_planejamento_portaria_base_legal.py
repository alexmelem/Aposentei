"""Iter159: regressão dos 16 motores (esquema + resultado + base_legal + PDF por perfil), planejamento-empresario,
GET /motores/base-normativa e portaria anual (GET/POST /admin/portarias, vale na hora). Cria só dados TEST_ e apaga por id.
A portaria de teste (2027-01) é marcada 'substituida' e seus norm_items 'retirado' no fim. Rode com -n 0."""
import io
import os
import sys
import uuid
from datetime import datetime

import pytest
import requests

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402
from test_iter156_motores_servicos import DADOS as D156  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": [], "portarias_em": []}
E = {}

PLAN = {"objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0", "media_atual": "4000",
        "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
DADOS = {**D156, "planejamento-empresario": PLAN}
CONSUMIDOR = ["isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario"]
PERFIL = {
    "contabil": ["conferencia-evento-folha", "conferencia-retencao", "simulacao-desoneracao", "conferencia-compensacao", "diagnostico-passivo",
                 "mapa-envelhecimento", "auditoria-exposicao", "mapa-auto-infracao", "requerimento-beneficio-trabalhador",
                 "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario"],
    "escritorio": ["conferencia-carta", "conferencia-pagamento", "requerimento-pagamento", "planejamento-empresario"],
    "empresa": ["planejamento-empresario"],
}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it159_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It159 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["tok"] = r.json()["session_token"]
    E["uid"], E["h"] = conta("cons")
    for k in ("escritorio", "contabil", "empresa"):
        _, h = conta(f"dono_{k}")
        body = {"name": f"TEST It159 {k} {SUF}", "kind": k}
        if k == "empresa":
            body["cnpj"] = "11222333000181"
        r = requests.post(f"{BASE}/offices", json=body, headers=h, timeout=30)
        if r.status_code != 200:
            print("OFFICE FAIL", k, r.status_code, r.text)
            continue
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 400, "bonus": 0, "quantidade": 400,
                                     "valor_pago": 0.0, "origem": "TEST_it159", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    for slug in CONSUMIDOR:
        p = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=E["adm"], timeout=30)
        assert p.status_code == 200, p.text
        if p.json().get("pedido_id"):
            C["pedidos"].append(p.json()["pedido_id"])
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    for oid in C["offices"]:
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    # restaura a portaria de teste pela rota de retirar (vale na hora, sem reiniciar); o resto é rede de segurança
    if DB.portarias.find_one({"inicio": "2027-01", "norma": {"$regex": "^TEST_"}, "status": "vigente"}):
        requests.post(f"{BASE}/admin/portarias/2027-01/retirar", headers=E["adm"], timeout=30)
    DB.portarias.update_many({"inicio": "2027-01", "norma": {"$regex": "^TEST_"}, "status": "vigente"}, {"$set": {"status": "substituida", "substituida_em": datetime.utcnow()}})
    DB.norm_items.update_many({"inicio": "2027-01", "norma": {"$regex": "^TEST_"}, "status": "vigente"}, {"$set": {"status": "retirado", "retirado_motivo": "TEST_it159 restaurado"}})


def _pdf_text(b: bytes) -> str:
    from pypdf import PdfReader
    return " ".join(" ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages).split())


# ---- regressão: 16 slugs, esquema
def test_16_slugs():
    assert len(M.MOTOR_DE) == 16 and "planejamento-empresario" in M.MOTOR_DE


@pytest.mark.parametrize("slug", list(M.MOTOR_DE))
def test_esquema(slug):
    r = requests.get(f"{BASE}/motores/{slug}/esquema", headers=E["h"], timeout=30)
    assert r.status_code == 200 and (r.json().get("campos") or r.json().get("tabela")), r.text[:200]


# ---- consumidor (admin isento): resultado + base_legal + PDF
@pytest.mark.parametrize("slug", CONSUMIDOR)
def test_consumidor_motor_pdf_base_legal(slug):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": DADOS[slug]}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    C["rids"].append(j["rid"])
    assert isinstance(j.get("base_legal"), list) and j["base_legal"][:len(M.BASE_LEGAL[M.MOTOR_DE[slug]])] == M.BASE_LEGAL[M.MOTOR_DE[slug]], j.get("base_legal")
    if M.MOTOR_DE[slug] in M.USA_TABELA:
        assert any("MPS/MF nº 13" in x for x in j["base_legal"]), j["base_legal"]
    p = requests.get(f"{BASE}/motores/resultado/{j['rid']}/pdf", params={"token": E["tok"]}, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF", (p.status_code, p.text[:200])
    t = _pdf_text(p.content)
    assert j["base_legal"][0].split(",")[0] in t, t[-800:]
    if slug == "planejamento-empresario":
        E["plan"] = j


# ---- escritório / contábil / empresa: todos os slugs do perfil, base_legal, PDF, crédito
@pytest.mark.parametrize("kind", ["contabil", "escritorio", "empresa"])
def test_office_motores(kind):
    if kind not in E:
        pytest.fail(f"não criou office {kind}")
    h, oid = E[kind]
    falhas = []
    for slug in PERFIL[kind]:
        us = requests.post(f"{BASE}/espaco/servico/{slug}/usar", json={"key": f"test_{SUF}_{slug}"}, headers=h, timeout=30)
        if us.status_code != 200:
            falhas.append((slug, "usar", us.status_code, us.text[:150]))
        r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": DADOS[slug]}, headers=h, timeout=60)
        if r.status_code != 200:
            falhas.append((slug, "motor", r.status_code, r.text[:200]))
            continue
        j = r.json()
        if not j.get("base_legal"):
            falhas.append((slug, "sem base_legal"))
        if slug == "planejamento-empresario":
            print(kind, "PLAN consumo", j.get("consumo"))
            E.setdefault("plan_consumo", {})[kind] = j.get("consumo")
        p = requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/pdf", headers=h, timeout=60)
        if p.status_code != 200 or p.content[:4] != b"%PDF":
            falhas.append((slug, "pdf", p.status_code))
    assert not falhas, falhas


def test_planejamento_custa_2_creditos():
    pc = E.get("plan_consumo") or {}
    assert set(pc) == {"contabil", "escritorio", "empresa"}, pc
    assert {k: c.get("creditos") for k, c in pc.items()} == {"contabil": 21, "escritorio": 21, "empresa": 27} and all(c.get("status") == "debitado" for c in pc.values()), pc  # v12


def test_catalogo_planejamento():
    it = {i["slug"]: i for i in requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()["itens"]}
    assert it["planejamento-empresario"]["preco_centavos"] == 14700  # dez/2026
    for p in ("contabil", "escritorio", "empresa"):
        sl = {i["slug"] for i in requests.get(f"{BASE}/catalogo", params={"perfil": p}, timeout=30).json()["itens"]}
        assert "planejamento-empresario" in sl, p


# ---- planejamento: conteúdo
def test_planejamento_resultado():
    j = E["plan"]
    rs = dict(j["resumo"]) if isinstance(j["resumo"][0], (list, tuple)) else {x.get("rotulo"): x.get("valor") for x in j["resumo"]}
    print("RESUMO", rs)
    for k in ("Aposenta em", "Faltam", "Percentual do benefício", "Base mensal para a meta", "Custo mensal", "Custo até aposentar", "Benefício estimado", "Média atual"):
        assert k in rs, k
    assert "anos" in rs["Faltam"] and rs["Média atual"] == "R$ 4.000,00" and rs["Base mensal para a meta"] != "acima do teto"
    tab = j["tabela"]
    assert len(tab["linhas"]) == 12 and len(tab["colunas"]) == 7
    mei = [l for l in tab["linhas"] if l[1].startswith("MEI")]
    assert all(l[3] == "R$ 81,05" for l in mei), mei  # 5% de 1.621,00
    aut_sm = next(l for l in tab["linhas"] if l[0] == "Salário mínimo" and l[1].startswith("Autônomo"))
    assert aut_sm[3] == "R$ 324,20", aut_sm  # 20% de 1.621
    pl_sm = next(l for l in tab["linhas"] if l[0] == "Salário mínimo" and l[1].startswith("Pró-labore"))
    assert pl_sm[3] == "R$ 178,31", pl_sm  # 11% no Simples
    teto = next(l for l in tab["linhas"] if l[0] == "Teto" and l[1].startswith("Autônomo"))
    assert teto[2] == "R$ 8.475,55"


def test_planejamento_fora_simples_31pct():
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": {**PLAN, "simples": "nao"}}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    pl = next(l for l in r.json()["tabela"]["linhas"] if l[0] == "Salário mínimo" and l[1].startswith("Pró-labore"))
    assert pl[3] == "R$ 502,51", pl  # 31% de 1.621


def test_planejamento_acima_do_teto():
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": {**PLAN, "valor_desejado": "20000"}}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    j = r.json()
    rs = dict(j["resumo"]) if isinstance(j["resumo"][0], (list, tuple)) else {x.get("rotulo"): x.get("valor") for x in j["resumo"]}
    assert rs["Base mensal para a meta"] == "acima do teto"
    assert any("não é alcançável" in a["texto"] for a in j["achados"])


@pytest.mark.parametrize("forma", ["autonomo", "mei"])
def test_planejamento_formas(forma):
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": {**PLAN, "forma": forma, "objetivo": "custo"}}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    rs = {x[0]: x[1] for x in r.json()["resumo"]} if isinstance(r.json()["resumo"][0], (list, tuple)) else {x["rotulo"]: x["valor"] for x in r.json()["resumo"]}
    if forma == "mei":  # iter160: custo da meta é como sócio; o custo MEI (5% de 1.621 = 81,05/mês) vai em linha própria
        assert rs["Benefício como MEI"] == "R$ 1.621,00" and "Custo como MEI até aposentar" in rs, rs


@pytest.mark.parametrize("faltando", ["nascimento", "media_atual", "valor_desejado"])
def test_planejamento_mo01(faltando):
    d = {k: v for k, v in PLAN.items() if k != faltando}
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": d}, headers=E["adm"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MO-01", r.text


# ---- base normativa
def test_base_normativa():
    r = requests.get(f"{BASE}/motores/base-normativa", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    sv = {s["slug"]: s for s in j["servicos"]}
    assert len(sv) == 16 and all(s["base_legal"] for s in sv.values())
    assert sv["planejamento-empresario"]["usa_tabela"] is True and "planejamento" in sv["planejamento-empresario"]["nome"].lower()  # v12: gancho — serviço
    ini = [t["inicio"] for t in j["tabelas"]]
    assert ini[0] == "2019-01" and "2026-01" in ini


# ---- portaria anual
def test_portarias_lista_admin():
    r = requests.get(f"{BASE}/admin/portarias", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    tb = {t["inicio"]: t for t in r.json()["tabelas"]}
    assert "2019-01" in tb and tb["2026-01"]["teto"] == 8475.55 and tb["2026-01"]["sm"] == 1621.0
    assert "MPS/MF nº 13" in tb["2026-01"]["norma"] and all(t["norma"] for t in tb.values())


def test_portarias_nao_admin_403():
    assert requests.get(f"{BASE}/admin/portarias", headers=E["h"], timeout=30).status_code == 403
    r = requests.post(f"{BASE}/admin/portarias", json={"inicio": "2027-01", "norma": "TEST_x nao admin", "sm": 1700, "faixas": [1700, 3000, 4500], "teto": 9000}, headers=E["h"], timeout=30)
    assert r.status_code == 403


@pytest.mark.parametrize("body", [{"faixas": [3000, 1700, 4500]}, {"teto": 4000}, {"sm": 2000}, {"faixas": [1700, 3000]}, {"inicio": "2027-13"}])
def test_portarias_invalida_422(body):
    b = {"inicio": "2027-01", "norma": "TEST_Portaria invalida", "sm": 1700, "faixas": [1700, 3000, 4500], "teto": 9000, **body}
    r = requests.post(f"{BASE}/admin/portarias", json=b, headers=E["adm"], timeout=30)
    print("422?", body, r.status_code, r.text[:200])
    assert r.status_code == 422, (r.status_code, r.text[:200])
    assert not DB.portarias.find_one({"norma": "TEST_Portaria invalida"})


def _retencao_2027():
    d = {"linhas": [{"competencia": "01/2027", "trabalhador": "TEST B", "remuneracao": "10000", "descontado": "0"}]}
    r = requests.post(f"{BASE}/office/motores/conferencia-retencao", json={"dados": d}, headers=E["contabil"][0], timeout=60)
    assert r.status_code == 200, r.text
    return r.json()["tabela"]["linhas"][0][3]


def test_portaria_vale_na_hora():
    antes = _retencao_2027()
    assert antes == "R$ 988,09", antes  # tabela 2026 aplicada a 01/2027
    b = {"inicio": "2027-01", "norma": f"TEST_Portaria Interministerial teste {SUF}", "sm": 1700, "faixas": [1700, 3000, 4500], "teto": 9000}
    r = requests.post(f"{BASE}/admin/portarias", json=b, headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    tb = {t["inicio"]: t for t in r.json()["tabelas"]}
    assert tb["2027-01"]["teto"] == 9000 and tb["2027-01"]["norma"] == b["norma"] and tb["2027-01"]["sm"] == 1700
    depois = _retencao_2027()
    assert depois == "R$ 1.054,50", depois  # 1700*7,5% + 1300*9% + 1500*12% + 4500*14%
    ni = list(DB.norm_items.find({"inicio": "2027-01", "norma": b["norma"], "status": "vigente"}, {"_id": 0, "serie": 1, "valor": 1}))
    assert {(x["serie"], x["valor"]) for x in ni} == {("salario_minimo", "1700.00"), ("teto_contribuicao", "9000.00")}, ni
    h = requests.get(f"{BASE}/admin/portarias", headers=E["adm"], timeout=30).json()["historico"]
    assert any(x["norma"] == b["norma"] and x["status"] == "vigente" for x in h)
