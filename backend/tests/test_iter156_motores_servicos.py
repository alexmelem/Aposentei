"""Iter156: motores dos serviços (/motores/{slug}/esquema, POST consumidor 402/admin, /ultimo, PDF, MO-01, /office/motores por perfil,
catálogo com os 3 novos, /espaco/servico/{slug}/pagina motor=true e /usar na_ferramenta, guia em atraso com Selic e multa).
Cria só dados TEST_ e apaga por id. Rode com -n 0."""
import os
import sys
import uuid
from datetime import date

import pytest
import requests

sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": []}
E = {}

PERFIL = {
    "contabil": ["conferencia-evento-folha", "conferencia-retencao", "simulacao-desoneracao", "conferencia-compensacao", "diagnostico-passivo",
                 "mapa-envelhecimento", "auditoria-exposicao", "mapa-auto-infracao", "requerimento-beneficio-trabalhador",
                 "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"],
    "escritorio": ["conferencia-carta", "conferencia-pagamento", "requerimento-pagamento", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"],
    "empresa": ["auditoria-exposicao", "mapa-auto-infracao", "conferencia-evento-folha", "mapa-envelhecimento", "diagnostico-passivo"],
}

# entradas mínimas válidas de cada motor
DADOS = {
    "conferencia-evento-folha": {"linhas": [{"competencia": "03/2025", "base_folha": "10000", "base_esocial": "9000", "inss_folha": "1000", "inss_declarado": "900"}]},
    "conferencia-retencao": {"linhas": [{"competencia": "03/2025", "trabalhador": "TEST A", "remuneracao": "5000", "descontado": "600", "outros_vinculos": "6000"}]},
    "simulacao-desoneracao": {"receita_bruta": "500000", "folha": "100000", "aliquota_cprb": "4.5", "ano": "2026"},
    "conferencia-compensacao": {"linhas": [{"competencia": "03/2023", "valor_indevido": "1000", "data_pagamento": "20/04/2023", "compensado": "0"}]},
    "diagnostico-passivo": {"linhas": [{"funcao": "TEST soldador", "trabalhadores": "5", "salario_medio": "3000", "anos_especial": "25", "recolhe_adicional": "nao", "meses": "60", "ltcat_atualizado": "nao"}]},
    "mapa-envelhecimento": {"linhas": [{"nome": "TEST X", "nascimento": "10/05/1964", "sexo": "m", "anos_especial": "0"}]},
    "auditoria-exposicao": {"linhas": [{"funcao": "TEST op", "setor": "prensa", "trabalhadores": "3", "agente": "ruído", "medicao": "90", "limite": "85", "anos_especial": "0", "codigo_gfip": "00", "epi_eficaz": "sim", "ltcat_ano": "2020"}]},
    "mapa-auto-infracao": {"numero": "TEST 123", "data_ciencia": "01/12/2026", "valor_principal": "10000", "multa": "7500", "juros": "1000", "tipo_multa": "oficio",
                           "competencia_inicial": "01/2019", "competencia_final": "12/2021", "houve_pagamento": "nao"},
    "conferencia-carta": {"especie": "idade", "sexo": "f", "der": "10/01/2024", "dib": "10/01/2024", "salario_beneficio": "3000", "rmi": "1900", "tempo_anos": "20", "media_calculada": "3200"},
    "conferencia-pagamento": {"linhas": [{"competencia": "01/2026", "bruto": "2000", "liquido": "1500"}, {"competencia": "02/2026", "bruto": "2000", "liquido": "1500"}]},
    "requerimento-pagamento": {"titular": "TEST Titular", "nb": "123", "linhas": [{"competencia": "01/2026", "bruto": "2000", "liquido": "1500"}]},
    "requerimento-beneficio-trabalhador": {"beneficio": next(iter(M.BENEFICIOS))},
    "isencao-ir-doenca-grave": {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "10/03/2022",
                                "linhas": [{"ano": "2020", "rendimento": "60000", "ir_retido": "5000"}, {"ano": "2022", "rendimento": "60000", "ir_retido": "6000"},
                                           {"ano": "2023", "rendimento": "60000", "ir_retido": "6000"}]},
    "restituicao-teto": {"linhas": [{"competencia": "03/2025", "tipo": "empregado", "remuneracao": "6000", "descontado": "650"},
                                    {"competencia": "03/2025", "tipo": "empregado", "remuneracao": "6000", "descontado": "650"}]},
    "guia-contribuicao-atraso": {"categoria": "ci_20", "nit": "12345678901", "linhas": [{"competencia": "01/2026", "salario": "3000"}, {"competencia": "01/2019", "salario": "2000"}]},
}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it156_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It156 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["uid"], E["h"] = conta("cons")
    r = requests.post(f"{BASE}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm_uid"] = r.json()["user"]["user_id"]
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    for k in ("escritorio", "contabil", "empresa"):
        _, h = conta(f"dono_{k}")
        body = {"name": f"TEST It156 {k} {SUF}", "kind": k}
        if k == "empresa":
            body["cnpj"] = "11222333000181"
        r = requests.post(f"{BASE}/offices", json=body, headers=h, timeout=30)
        if r.status_code != 200:
            print("OFFICE FAIL", k, r.status_code, r.text)
            continue
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid)
        from datetime import datetime as _dt
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 400, "bonus": 0, "quantidade": 400,
                                     "valor_pago": 0.0, "origem": "TEST_it156", "ativo": True, "expira_em": None, "paid_at": _dt.utcnow(), "at": _dt.utcnow()})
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


# ---- esquema de cada motor
@pytest.mark.parametrize("slug", list(M.MOTOR_DE))
def test_esquema(slug):
    r = requests.get(f"{BASE}/motores/{slug}/esquema", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["slug"] == slug and j["intro"] and (j.get("campos") or j.get("tabela")) and j["documentos"], j
    assert all(d["nome"] and d["deve_conter"] for d in j["documentos"])


def test_esquema_inexistente_404():
    assert requests.get(f"{BASE}/motores/nao-existe/esquema", headers=E["h"], timeout=30).status_code == 404


# ---- consumidor sem pagamento
@pytest.mark.parametrize("slug", ["isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"])
def test_consumidor_sem_pagamento_402(slug):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": DADOS[slug]}, headers=E["h"], timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "servico_nao_pago", r.text


# ---- admin (isenta): pedido libera e motor calcula
@pytest.mark.parametrize("slug", ["isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"])
def test_admin_pedido_e_motor(slug):
    r = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=E["adm"], timeout=30)
    print("PEDIDO", slug, r.status_code, r.text[:300])
    if r.status_code == 200 and r.json().get("pedido_id"):
        C["pedidos"].append(r.json()["pedido_id"])
    assert r.status_code == 200, r.text
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": DADOS[slug]}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    assert j["titulo"] and j["resumo"] and j["achados"] and j["roteiro"] and j["documentos"], j.keys()
    E[f"r_{slug}"] = j
    u = requests.get(f"{BASE}/motores/{slug}/ultimo", headers=E["adm"], timeout=30)
    assert u.status_code == 200 and u.json()["rid"] == j["rid"], u.text
    tok = E["adm"]["Authorization"].split()[1]
    p = requests.get(f"{BASE}/motores/resultado/{j['rid']}/pdf", params={"token": tok}, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF", (p.status_code, p.text[:200])


def test_isencao_valores():
    j = E["r_isencao-ir-doenca-grave"]
    print("ISENCAO", j["resumo"], j["tabela"]["linhas"])
    ln = {x[0]: x for x in j["tabela"]["linhas"]}
    assert ln["2020"][4] == "antes do laudo"
    assert ln["2022"][2] == "83%"  # março a dezembro = 10/12
    assert ln["2023"][4] == "a restituir"
    # 6000*10/12 + 6000 = 11000
    assert "11.000,00" in j["resumo"][2]["valor"], j["resumo"]


def test_restituicao_teto_valores():
    j = E["r_restituicao-teto"]
    print("TETO", j["resumo"], j["tabela"]["linhas"])
    ln = j["tabela"]["linhas"][0]
    assert ln[-1] == "a restituir", ln


def test_guia_selic_multa_e_indenizacao():
    j = E["r_guia-contribuicao-atraso"]
    print("GUIA", j["resumo"], j["tabela"]["linhas"], [a["texto"] for a in j["achados"]])
    assert any("mais de 5 anos" in a["texto"] for a in j["achados"]), j["achados"]
    ln = j["tabela"]["linhas"][0]
    assert ln[0] == "01/2026" and ln[2] == "R$ 600,00", ln
    assert ln[3] == "R$ 120,00", ln  # multa limitada a 20%
    assert ln[4] != "a calcular", "Selic indisponível"
    assert DB.indices.find_one({"serie": "selic_mensal"}), "cache Selic não gravado"


def test_guia_multa_unit():
    # multa 0,33% ao dia: vencimento 16/11/2026 (15 = domingo) -> pagamento 26/11/2026 = 10 dias = 3,3%
    r = M.guia_atraso({"categoria": "ci_20", "data_pagamento": "26/11/2026", "linhas": [{"competencia": "10/2026", "salario": "1621"}]}, date(2026, 11, 26), {})
    ln = r["tabela"]["linhas"][0]
    print("UNIT", ln)
    assert ln[3] == M._brl(round(1621 * .2 * .033, 2)), ln


# ---- validação MO-01
@pytest.mark.parametrize("slug,dados", [("isencao-ir-doenca-grave", {"doenca": "Gripe", "data_laudo": "01/01/2022"}),
                                         ("guia-contribuicao-atraso", {"linhas": [{"competencia": "01/2026"}]}),
                                         ("restituicao-teto", {"linhas": []})])
def test_validacao_mo01(slug, dados):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": dados}, headers=E["adm"], timeout=30)
    assert r.status_code == 422, r.text
    d = r.json()["detail"]
    assert d["codigo"] == "MO-01" and isinstance(d["texto"], str) and d["texto"], d


# ---- catálogo
def test_catalogo_consumidor():
    it = {i["slug"]: i for i in requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()["itens"]}
    pr = [it[s].get("preco_centavos") for s in ("isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso")]
    assert pr == [6300, 4200, 2100], pr  # dez/2026: créditos do similar no escritório (9, 6, 3) x R$ 7


def test_catalogo_contabil_e_escritorio():
    ct = {i["slug"] for i in requests.get(f"{BASE}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["itens"]}
    print("CONTABIL", sorted(ct))
    assert set(PERFIL["contabil"]) <= ct, set(PERFIL["contabil"]) - ct
    assert "peca-judicial-recurso" not in ct
    es = {i["slug"] for i in requests.get(f"{BASE}/catalogo", params={"perfil": "escritorio"}, timeout=30).json()["itens"]}
    assert {"isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"} <= es


# ---- espaço do escritório/contábil/empresa
@pytest.mark.parametrize("kind", ["contabil", "escritorio", "empresa"])
def test_office_motores_perfil(kind):
    if kind not in E:
        pytest.fail(f"não criou office {kind}")
    h, oid = E[kind]
    falhas = []
    for slug in PERFIL[kind]:
        pg = requests.get(f"{BASE}/espaco/servico/{slug}/pagina", headers=h, timeout=30)
        if pg.status_code != 200 or pg.json().get("motor") is not True:
            falhas.append((slug, "pagina", pg.status_code, pg.text[:150]))
        us = requests.post(f"{BASE}/espaco/servico/{slug}/usar", json={"key": f"test_{SUF}_{slug}"}, headers=h, timeout=30)
        if us.status_code != 200 or (us.json().get("consumo") or {}).get("status") != "na_ferramenta":
            falhas.append((slug, "usar", us.status_code, us.text[:150]))
        r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": DADOS[slug]}, headers=h, timeout=60)
        if r.status_code != 200:
            falhas.append((slug, "motor", r.status_code, r.text[:200]))
            continue
        c1 = r.json().get("consumo")
        r2 = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": DADOS[slug]}, headers=h, timeout=60)
        c2 = r2.json().get("consumo") if r2.status_code == 200 else r2.text
        print(kind, slug, "C1", c1, "C2", c2)
        if not (isinstance(c2, dict) and c2.get("repetido") is True):
            falhas.append((slug, "repetido", c1, c2))
        p = requests.get(f"{BASE}/office/motores/resultado/{r.json()['rid']}/pdf", headers=h, timeout=60)
        if p.status_code != 200 or p.content[:4] != b"%PDF":
            falhas.append((slug, "pdf", p.status_code))
    assert not falhas, falhas


@pytest.mark.parametrize("kind,slug", [("empresa", "conferencia-carta"), ("empresa", "isencao-ir-doenca-grave"), ("escritorio", "conferencia-evento-folha"),
                                       ("contabil", "conferencia-carta")])
def test_office_outro_perfil_recusado(kind, slug):
    if kind not in E:
        pytest.fail(f"não criou office {kind}")
    h, _ = E[kind]
    r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": DADOS[slug]}, headers=h, timeout=30)
    assert r.status_code in (403, 404), (r.status_code, r.text)


def test_office_consumidor_sem_espaco_negado():
    r = requests.post(f"{BASE}/office/motores/restituicao-teto", json={"dados": DADOS["restituicao-teto"]}, headers=E["h"], timeout=30)
    assert r.status_code in (401, 403, 404), r.text


def test_ler_ia_imagem_simples():
    import io
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (600, 200), "white")
    ImageDraw.Draw(im).text((10, 80), "Informe de rendimentos 2023 - IR retido 5.000,00", fill="black")
    b = io.BytesIO()
    im.save(b, "PNG")
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave/ler", files={"file": ("t.png", b.getvalue(), "image/png")}, headers=E["adm"], timeout=120)
    print("LER", r.status_code, r.text[:400])
    assert r.status_code == 200 or (r.status_code == 502 and r.json()["detail"]["codigo"] == "MO-05"), r.text
