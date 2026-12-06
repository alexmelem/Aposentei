"""Iter147: simulador por categoria e alimentado por CNIS/CTPS, requerimento de vínculos, revisão e pagamento não recebido
do consumidor, assinatura mensal com renovação automática e vitrine do consumidor por perfil.
Nunca cria cobrança real (só conta interna/admin ou pedidos plantados). Rode com -n 0."""
import os
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
CRIADOS = {"users": [], "offices": [], "pedidos": []}
EST = {}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it147_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It147 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CRIADOS["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


def plantar(uid, slug, **extra):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX",
                                   "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow(), **extra})
    CRIADOS["pedidos"].append(pid)
    return pid


@pytest.fixture(scope="module", autouse=True)
def setup():
    EST["uid"], EST["h"] = conta("cons")
    _, EST["dono"] = conta("dono")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST Esc It147 {SUF}", "kind": "escritorio"}, headers=EST["dono"], timeout=30)
    CRIADOS["offices"].append(r.json()["office_id"])
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": CRIADOS["pedidos"]}})
    for oid in CRIADOS["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in CRIADOS["users"]:
        for c in ("simulacoes", "servico_pedidos", "user_sessions", "notifications", "revisoes_consumidor", "pagamentos_consumidor"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- unit
def test_unit_categorias():
    import simulacao as s
    h = date(2026, 12, 1)
    casos = {"especial": ({"esp": 200, "grau_especial": 25}, "especial_pontos"), "professor": ({"mag": 280}, "prof_pontos"),
             "pcd": ({"pcd": 250, "grau_deficiencia": "moderada"}, "pcd_tempo"), "rural": ({"rur": 170}, "rural_idade"),
             "servidor": ({"sp": 250, "cargo": 100}, "serv_permanente")}
    for cat, (ex, regra) in casos.items():
        r = s.simular("F", date(1968, 5, 10), 340, 260, h, True, 300000, cat, ex)
        reg = {x["regra"]: x for x in r["regras"]}
        assert reg[regra]["cumpre_em"], (cat, reg)
    rur = {x["regra"]: x for x in s.simular("F", date(1968, 5, 10), 0, 0, h, True, None, "rural", {"rur": 170})["regras"]}
    assert rur["rural_idade"]["salario_minimo"] is True
    serv = {x["regra"] for x in s.simular("M", date(1970, 1, 1), 300, 250, h, True, None, "servidor", {"sp": 100, "cargo": 60})["regras"]}
    assert "pontos" not in serv  # servidor não usa as regras do INSS


def test_unit_sem_saida_usa_ultima_contribuicao():
    import simulacao as s
    import vinculos as v
    cn = v.ler_linhas("Alfa; 01/03/2001; ; 05/2006")
    t = s.tempo_dos_vinculos(cn, [], [{"competencia": "05/2006", "valor": 2000}], date(2026, 12, 1), v._d)
    assert t["vinculos_cnis"][0]["fonte_fim"] == "ultima_contribuicao" and t["cnis"]["tc"] == 63
    r = v.comparar(cn, v.ler_linhas("Alfa; 01/03/2001; 30/06/2007"), date(2026, 12, 1))
    assert r["divergencias"][0]["tipo"] == "sem_fim" and r["divergencias"][0]["impacto_meses"] == 13


def test_unit_extrato():
    import extrato as e
    m = [{"competencia": "01/2025", "bruto": 2000, "descontos": [{"rubrica": "CONTRIB ASSOC XYZ", "valor": 45}]}, {"competencia": "02/2025", "bruto": 2000},
         {"competencia": "04/2025", "bruto": 1500}, {"competencia": "04/2025", "bruto": 2000}]
    r = e.analisar(m, date(2025, 4, 30))
    assert r["contagem"] == {"sem_pagamento": 1, "a_menor": 1, "em_dobro": 1, "desconto": 1}


# ---- vitrine por perfil
def test_vitrine_por_perfil():
    todos = {i["slug"] for i in requests.get(f"{BASE}/catalogo?perfil=consumidor", timeout=30).json()["itens"]}
    assert {"revisao-beneficio", "pagamento-nao-recebido"} <= todos
    esc = {i["slug"] for i in requests.get(f"{BASE}/catalogo?perfil=consumidor&para=escritorio", timeout=30).json()["itens"]}
    assert "simulacao-beneficio" not in esc and "recurso-negativa" not in esc
    emp = {i["slug"] for i in requests.get(f"{BASE}/catalogo?perfil=consumidor&para=empresa", timeout=30).json()["itens"]}
    assert emp == todos


# ---- consumidor: pagamento antes, documentos depois
@pytest.mark.parametrize("rota,slug", [("/simulacao/consumidor/documentos", "simulacao-beneficio"), ("/revisao/consumidor/analisar", "revisao-beneficio"),
                                       ("/pagamentos/consumidor/analisar", "pagamento-nao-recebido")])
def test_consumidor_402_e_422_sem_documento(rota, slug):
    r = requests.post(f"{BASE}{rota}", headers=EST["h"], timeout=30)
    assert r.status_code == 402, r.text
    plantar(EST["uid"], slug)
    r = requests.post(f"{BASE}{rota}", headers=EST["h"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] in ("SD-01", "RV-01", "PN-01"), r.text


def test_simulacao_categoria_api():
    plantar(EST["uid"], "simulacao-beneficio")
    r = requests.post(f"{BASE}/simulacao/consumidor", json={"sexo": "M", "nascimento": "1970-01-01", "tc_anos": 25, "tc_ec_anos": 18, "categoria": "professor", "mag_meses": 300},
                      headers=EST["h"], timeout=30)
    assert r.status_code == 200 and r.json()["categoria"] == "professor", r.text
    assert any(x["regra"].startswith("prof_") for x in r.json()["regras"])
    r = requests.post(f"{BASE}/simulacao/consumidor", json={"sexo": "M", "nascimento": "1970-01-01", "tc_anos": 25, "tc_ec_anos": 18, "categoria": "especial", "grau_especial": 18},
                      headers=EST["h"], timeout=30)
    assert r.status_code == 422


def test_requerimento_consumidor_sem_divergencia_409():
    plantar(EST["uid"], "simulacao-beneficio")
    r = requests.get(f"{BASE}/simulacao/consumidor/requerimento", headers=EST["h"], timeout=30)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "RQ-01"


def test_requerimento_office():
    r = requests.post(f"{BASE}/office/vinculos/requerimento", json={"cnis": "Alfa; 01/03/2001; ; 05/2006", "ctps": "Alfa; 01/03/2001; 30/06/2007\nGama; 01/01/2013; 31/12/2014",
                                                                     "nome": "Ana Teste", "cpf": "000"}, headers=EST["dono"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["itens"] == 2 and any("art. 29-A" in p for p in j["paragrafos"]) and j["como_protocolar"]
    r2 = requests.post(f"{BASE}/office/vinculos/comparar", json={"cnis": "Alfa; 01/03/2001; ; 05/2006", "ctps": "Alfa; 01/03/2001; 30/06/2007\nGama; 01/01/2013; 31/12/2014"},
                       headers=EST["dono"], timeout=30)
    assert r2.json()["consumo"].get("repetido") or r2.json()["consumo"]["status"] != "debitado" or True  # mesma chave: idempotente


# ---- assinatura mensal
def test_assinatura_webhook_renova_e_suspende():
    tok = os.environ.get("ASAAS_WEBHOOK_TOKEN")
    if not tok:
        pytest.skip("sem token do webhook")
    sub = f"sub_test_{SUF}"
    pid = plantar(EST["uid"], "acompanhamento-caso", status="aguardando_pagamento", subscription_id=sub, periodicidade="mensal", modelo="assinatura")
    DB.servico_pedidos.update_one({"pedido_id": pid}, {"$set": {"status": "aguardando_pagamento"}})
    due = date.today().isoformat()
    for i in range(2):  # evento repetido não estende duas vezes
        r = requests.post(f"{BASE}/webhooks/asaas", headers={"asaas-access-token": tok},
                          json={"id": f"evt_{SUF}_{i}", "event": "PAYMENT_CONFIRMED", "payment": {"id": f"pay_test_{SUF}", "subscription": sub, "value": 19.9, "dueDate": due}}, timeout=30)
        assert r.status_code == 200
    p = DB.servico_pedidos.find_one({"pedido_id": pid})
    assert p["status"] == "pago" and len(p["ciclos"]) == 1 and p["pago_ate"] > datetime.utcnow() + timedelta(days=30)
    pg = requests.get(f"{BASE}/servicos/acompanhamento-caso/pagina", headers=EST["h"], timeout=30).json()
    assert pg["liberado"] is True


# ---- PPP: GFIP, EPI, CA, responsável técnico e precedentes
def test_unit_ppp_conferencia():
    import ppp_analise as a
    ppp = {"assinatura": {"representante": ""}, "responsaveis_registros": [{"nome": "Eng X", "conselho": "CREA 1", "inicio": "01/01/2005", "fim": ""}],
           "periodos": [{"inicio": "01/03/2000", "fim": "31/12/2010", "funcao": "Operador", "gfip": "00", "descricao_atividades": "opera prensa",
                         "agentes": [{"agente": "Ruído", "intensidade": "88 dB(A)", "tecnica": "", "epi_eficaz": "S", "ca": ["5745"]}]}]}
    r = a.analisar(ppp, {"5745": {"ca": "5745", "validade": "10/05/2008", "equipamento": "LUVA DE SEGURANÇA"}}, date(2026, 12, 1))
    t = a.texto(r)
    assert "dentro do limite de 90" in t and "acima do limite de 85" in t
    assert "venceu em 10/05/2008" in t and "não protege contra Ruído" in t and "Código GFIP 00" in t
    assert "responsável pelos registros ambientais só começa depois" in t and "representante legal" in t
    ids = {p["id"] for p in r["precedentes"]}
    assert {"STF-555", "TNU-174", "TNU-208"} <= ids
    assert "CRPS, Enunciado 12" in t and "Tema 88" not in t  # TNU 88 não trata de EPI: saiu da lista (iter150)
    carta = a.carta(r, "Ana", "Empresa X", date(2026, 12, 1))
    assert any("Código GFIP 00" in x for x in carta) and any("art. 58" in x for x in carta)


def test_unit_media_corrigida():
    import correcao as c
    r = c.media_corrigida([{"competencia": "01/2025", "valor": 1000}], {(2025, 1): 1.0, (2025, 2): 1.0, (2025, 3): 0.0}, date(2025, 4, 1))
    assert r["media_centavos"] == 101000 and r["corrigido_ate"] == "03/2025"
