"""Iter146: cobrança ligada (consumidor 402 / escritório consome crédito), simulador EC 103/2019, correção de vínculos e perícia.
Cria usuários/escritórios TEST_ (conftest converte signup em CPF + PIN), planta servico_pedidos 'pago' e apaga tudo por id no fim.
NÃO grava em db.base_aprovacoes nem na planilha. Rode com -n 0."""
import os
import sys
import uuid
from datetime import date
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
CRIADOS = {"users": [], "offices": [], "pedidos": []}
EST = {}
SIM = {"sexo": "F", "nascimento": "1968-05-10", "tc_anos": 28, "tc_meses": 4, "tc_ec_anos": 21, "tc_ec_meses": 0}
JUROS = {"regra": "juros_simples_por_faixa", "entradas": {"valor": "1000", "inicio": "2022-01", "fim": "2022-03"}}
DEC = {"escolha": "ajuizar", "motivo": "TEST decisão fundamentada do advogado com mais de quarenta caracteres."}
CNIS = "Padaria Pão Bom; 01/02/2010; \nMetalúrgica Alfa; 01/06/2015; 30/05/2018\nEmpresa Fantasma; 01/01/2019; 01/06/2019"
CTPS = "Padaria Pao Bom Ltda; 01/02/2010; 31/12/2014\nMetalurgica Alfa; 01/09/2015; 30/05/2018\nLoja Beta; 01/03/2020; 30/11/2022"


def conta(nome):
    em = f"test_it146_{nome}_{SUF}@exemplo.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": em, "password": "Teste123!", "name": f"TEST It146 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CRIADOS["users"].append(j["user"]["user_id"])
    return em, j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


def escritorio(h, nome):
    r = requests.post(f"{BASE}/offices", json={"name": nome, "kind": "escritorio"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    CRIADOS["offices"].append(r.json()["office_id"])
    return r.json()["office_id"]


def plantar(uid, slug):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX",
                                   "status": "pago", "created_at": __import__("datetime").datetime.utcnow(), "paid_at": __import__("datetime").datetime.utcnow()})
    CRIADOS["pedidos"].append(pid)


def saldo(oid):
    return sum(g.get("quantidade", 0) for g in DB.credit_grants.find({"office_id": oid}))


@pytest.fixture(scope="module", autouse=True)
def setup_e_limpeza():
    _, EST["uid"], EST["h"] = conta("cons")
    _, EST["adm_uid"], EST["adm"] = conta("adm")
    DB.users.update_one({"user_id": EST["adm_uid"]}, {"$set": {"role": "admin"}})
    _, _, EST["dono"] = conta("dono")
    EST["office"] = escritorio(EST["dono"], f"TEST Escritório Cobrança {SUF}")
    _, _, EST["dono2"] = conta("dono2")
    EST["office2"] = escritorio(EST["dono2"], f"TEST Escritório Vínculos {SUF}")
    em_a, _, ha = conta("apoio")
    tok = requests.post(f"{BASE}/office/invites", json={"email": em_a, "role": "apoio"}, headers=EST["dono"], timeout=30).json()["invite_token"]
    assert requests.post(f"{BASE}/offices/invites/{tok}/accept", headers=ha, timeout=30).status_code == 200
    EST["apoio"] = ha
    yield
    if os.environ.get("KEEP_UI") == "1":
        import json
        json.dump({**CRIADOS, "uid": EST["uid"], "office2": EST["office2"]}, open("/tmp/it146_ui.json", "w"))
        return
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": CRIADOS["pedidos"]}})
    for oid in CRIADOS["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in CRIADOS["users"]:
        DB.simulacoes.delete_many({"user_id": uid})
        DB.servico_pedidos.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


# ---- unit: simulacao.py
def test_unit_simulador_mulher():
    import simulacao as s
    r = s.simular("F", date(1968, 5, 10), 28 * 12 + 4, 21 * 12, date(2026, 12, 6))
    reg = {x["regra"]: x for x in r["regras"]}
    assert "pedagio_50" not in reg
    assert reg["idade_progressiva"]["cumpre_em"][:7] == "2028-12" and reg["idade_progressiva"]["percentual"] == 90
    assert reg["idade_progressiva"]["idade"] == "60 anos e 7 meses" or reg["idade_progressiva"]["idade"].startswith("60 anos")
    assert reg["idade"]["cumpre_em"][:7] == "2030-06"
    assert reg["pontos"]["cumpre_em"][:7] == "2033-07"
    assert reg["pedagio_100"]["cumpre_em"][:7] == "2037-08" and reg["pedagio_100"]["percentual"] == 100
    assert r["primeira"]["regra"] == "idade_progressiva"


def test_unit_pedagio50_so_ate_2_anos():
    import simulacao as s
    r = s.simular("M", date(1965, 1, 1), 35 * 12 + 6, 34 * 12, date(2026, 12, 6))
    assert any(x["regra"] == "pedagio_50" for x in r["regras"])
    r2 = s.simular("M", date(1965, 1, 1), 35 * 12 + 6, 32 * 12 + 11, date(2026, 12, 6))  # faltavam 25 meses
    assert not any(x["regra"] == "pedagio_50" for x in r2["regras"])


# ---- consumidor: cobrança
def test_revisao_consumidor_sem_pago_402_admin_passa():
    r = requests.post(f"{BASE}/revisao/consumidor", json={"dados": {}}, headers=EST["h"], timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "servico_nao_pago", r.text
    r = requests.post(f"{BASE}/revisao/consumidor", json={"dados": {}}, headers=EST["adm"], timeout=30)
    assert r.status_code == 200, r.text


def test_revisao_e_pagamentos_voltaram_a_venda():
    """Iter147: revisão e pagamento não recebido passaram a entregar resultado (conta interna: liberado sem cobrança real)."""
    for slug in ("revisao-beneficio", "pagamento-nao-recebido"):
        r = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=EST["adm"], timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "pago", r.text
        CRIADOS["pedidos"].append(r.json()["pedido_id"])


def test_pedido_simulacao_pericia_segue_normal_admin():
    for slug in ("simulacao-beneficio", "preparacao-pericia"):
        r = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=EST["adm"], timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "pago", r.text
        CRIADOS["pedidos"].append(r.json()["pedido_id"])


def test_simulacao_consumidor_402_depois_pago():
    r = requests.post(f"{BASE}/simulacao/consumidor", json=SIM, headers=EST["h"], timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "servico_nao_pago"
    plantar(EST["uid"], "simulacao-beneficio")
    r = requests.post(f"{BASE}/simulacao/consumidor", json=SIM, headers=EST["h"], timeout=30)
    assert r.status_code == 200, r.text
    reg = {x["regra"]: x for x in r.json()["regras"]}
    assert reg["idade_progressiva"]["cumpre_em"][:7] == "2028-12" and reg["idade_progressiva"]["percentual"] == 90
    assert reg["idade"]["cumpre_em"][:7] == "2030-06" and reg["pontos"]["cumpre_em"][:7] == "2033-07" and reg["pedagio_100"]["cumpre_em"][:7] == "2037-08"
    assert "pedagio_50" not in reg
    u = requests.get(f"{BASE}/simulacao/consumidor/ultima", headers=EST["h"], timeout=30).json()
    assert u["entrada"]["nascimento"] == "1968-05-10" and u["resultado"]["primeira"]["regra"] == "idade_progressiva"


def test_simulacao_incoerente_422():
    r = requests.post(f"{BASE}/simulacao/consumidor", json={**SIM, "tc_ec_anos": 29}, headers=EST["h"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "SI-02", r.text


def test_pericia_consumidor():
    b = {"tipo": "acidente", "condicao": "TEST lesão no joelho", "tem_laudo": False, "data_pericia": "2026-12-20"}
    r = requests.post(f"{BASE}/pericia/consumidor", json=b, headers=EST["h"], timeout=30)
    assert r.status_code == 402
    plantar(EST["uid"], "preparacao-pericia")
    r = requests.post(f"{BASE}/pericia/consumidor", json=b, headers=EST["h"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert all(k in j for k in ("levar", "preparo", "perguntas", "depois", "agenda"))
    assert j["preparo"][0].startswith("Sem laudo") and any("CAT" in x for x in j["levar"]) and "Faltam" in j["agenda"]
    j2 = requests.post(f"{BASE}/pericia/consumidor", json={"tipo": "bpc", "tem_laudo": True}, headers=EST["h"], timeout=30).json()
    assert any("CadÚnico" in x for x in j2["levar"]) and not j2["preparo"][0].startswith("Sem laudo") and j2["agenda"] is None


def test_regressao_recurso_conferencia_liberam():
    for slug in ("recurso-negativa", "relatorio-caso"):
        assert requests.get(f"{BASE}/servicos/{slug}/pagina", headers=EST["h"], timeout=30).json()["liberado"] is False
        plantar(EST["uid"], slug)
        assert requests.get(f"{BASE}/servicos/{slug}/pagina", headers=EST["h"], timeout=30).json()["liberado"] is True


# ---- escritório: crédito (10 de boas-vindas; calc 2, mapa 5, simulação 2, perícia 1, vínculos 2)
def test_office_calc_debita_e_idempotente():
    r = requests.post(f"{BASE}/office/calculos", json=JUROS, headers=EST["dono"], timeout=30)
    assert r.status_code == 200, r.text
    c = r.json()["consumo"]
    assert c["status"] == "debitado" and c["creditos"] == 2, c
    assert saldo(EST["office"]) == 8
    r = requests.post(f"{BASE}/office/calculos", json=JUROS, headers=EST["dono"], timeout=30)
    assert r.json()["consumo"].get("repetido") is True and saldo(EST["office"]) == 8, r.json()["consumo"]


def test_office_mapa_so_concluido_debita():
    r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": {}}, headers=EST["dono"], timeout=30)
    assert r.status_code == 200 and "consumo" not in r.json() and saldo(EST["office"]) == 8
    r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": {}, "decisao": DEC}, headers=EST["dono"], timeout=30)
    assert r.status_code == 200 and r.json()["concluido"] is True and r.json()["consumo"]["creditos"] == 5, r.text
    assert saldo(EST["office"]) == 3


def test_office_simulacao_pericia_debitam_e_sem_saldo_402():
    r = requests.post(f"{BASE}/office/simulacao", json=SIM, headers=EST["dono"], timeout=30)
    assert r.status_code == 200 and r.json()["consumo"]["creditos"] == 2, r.text
    r = requests.post(f"{BASE}/office/pericia", json={"tipo": "temporaria", "trabalho": "pedreiro"}, headers=EST["dono"], timeout=30)
    assert r.status_code == 200 and r.json()["consumo"]["creditos"] == 1, r.text
    assert saldo(EST["office"]) == 0
    r = requests.post(f"{BASE}/office/vinculos/comparar", json={"cnis": CNIS, "ctps": CTPS}, headers=EST["dono"], timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente", r.text
    r = requests.post(f"{BASE}/office/calculos", json={**JUROS, "entradas": {**JUROS["entradas"], "valor": "2000"}}, headers=EST["dono"], timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente", r.text


def test_office_apoio_403():
    for path, b in (("/office/calculos", JUROS), ("/office/revisao/mapa", {"dados": {}}), ("/office/simulacao", SIM),
                    ("/office/vinculos/comparar", {"cnis": CNIS, "ctps": CTPS}), ("/office/pericia", {"tipo": "bpc"})):
        r = requests.post(f"{BASE}{path}", json=b, headers=EST["apoio"], timeout=30)
        assert r.status_code == 403, (path, r.status_code, r.text)


def test_office_vinculos_divergencias():
    r = requests.post(f"{BASE}/office/vinculos/comparar", json={"cnis": CNIS, "ctps": CTPS}, headers=EST["dono2"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    tipos = {x["tipo"]: x for x in j["divergencias"]}
    assert set(tipos) == {"ausente_cnis", "sem_fim", "inicio", "ausente_ctps"}, list(tipos)
    assert tipos["ausente_cnis"]["empregador"] == "Loja Beta" and tipos["ausente_ctps"]["empregador"] == "Empresa Fantasma"
    assert all(x["como_corrigir"] and x["documentos"] for x in j["divergencias"])
    assert j["consumo"]["creditos"] == 2
    r = requests.post(f"{BASE}/office/vinculos/comparar", json={"cnis": CNIS, "ctps": CTPS.replace("01/09/2015", "01/06/2015").replace("30/05/2018", "30/09/2018")}, headers=EST["dono2"], timeout=30)
    assert any(x["tipo"] == "fim" for x in r.json()["divergencias"]), r.text


def test_office_vinculos_vazio_422():
    r = requests.post(f"{BASE}/office/vinculos/comparar", json={"cnis": "", "ctps": CTPS}, headers=EST["dono2"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "VI-01", r.text


def test_office_calc_case_invalido_nao_cobra():
    """Revisão de código: o crédito não deveria ser debitado se o caso informado não existe (resultado não entregue)."""
    antes = saldo(EST["office2"])
    r = requests.post(f"{BASE}/office/calculos", json={**JUROS, "case_id": "case_inexistente_test"}, headers=EST["dono2"], timeout=30)
    assert r.status_code in (403, 404), r.text
    assert saldo(EST["office2"]) == antes, f"debitou {antes - saldo(EST['office2'])} crédito(s) sem entregar o resultado"


def test_office_mapa_case_invalido_nao_cobra():
    """Revisão de código: mapa concluído com case_id inexistente também debita antes de validar o caso."""
    DB.credit_grants.update_one({"grant_id": f"gr_bv_{EST['office2']}"}, {"$inc": {"quantidade": 10}})  # só o escritório TEST_
    antes = saldo(EST["office2"])
    r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": {"x": 1}, "decisao": DEC, "case_id": "case_inexistente_test"}, headers=EST["dono2"], timeout=30)
    assert r.status_code in (403, 404), r.text
    assert saldo(EST["office2"]) == antes, f"debitou {antes - saldo(EST['office2'])} crédito(s) sem entregar o resultado"
