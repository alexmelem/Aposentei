"""Iter199: planejamento (órgão público RGPS/RPPS: DTC/DTS e CTC; sócio sem INSS), glossário em linguagem simples no fim
dos relatórios, lembrete de documento faltante (seguir-sem-docs -> notificação; upload -> 'refaça o resultado').
Dados TEST criados (pedidos, aceites, documentos, notificações, motor_resultados) são apagados por id no final."""
import os
import sys
import uuid
from datetime import date, datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
E = {"rids": [], "peds": [], "docs": []}
GLOS = "Palavras deste relatório, em linguagem simples"
PLAN = {"cliente": "TEST_ 199", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    E["cli"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["uid"] = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    assert DB.docs_aceites.count_documents({"user_id": E["uid"]}) == 0, "cliente já tinha aceite"
    E["t0"] = datetime.now(timezone.utc)
    pid = f"sp_TEST199_{uuid.uuid4().hex[:6]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid"], "slug": "planejamento-empresario", "nome": "TEST_ planejamento", "centavos": 0,
                                   "forma": "PIX", "periodicidade": None, "status": "pago", "created_at": E["t0"], "isento": True})
    E["peds"].append(pid)
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": E["peds"]}})
    DB.docs_aceites.delete_many({"user_id": E["uid"], "slug": "planejamento-empresario"})
    DB.documents.delete_many({"doc_id": {"$in": E["docs"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": E["rids"]}})
    DB.lembretes_planejamento.delete_many({"rid": {"$in": E["rids"]}})
    DB.notifications.delete_many({"user_id": E["uid"], "created_at": {"$gte": E["t0"]},
                                  "title": {"$in": ["Você seguiu sem alguns documentos", "Documento recebido: refaça o resultado"]}})


def rodar(slug, dados, h=None):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": dados}, headers=h or E["adm"], timeout=60)
    assert r.status_code == 200, r.text[:400]
    j = r.json()
    if j.get("rid"):
        E["rids"].append(j["rid"])
    return j


def bloco(r, t):
    return next((b for b in r.get("blocos") or [] if b["titulo"] == t), None)


def textos(r):
    return " ".join([a["texto"] for a in r["achados"]] + [f"{p['onde']} {p['texto']}" for p in r["roteiro"]])


# --- esquema do planejamento: novos campos condicionais e documentos DTC/CTC com como_obter
def test_esquema_planejamento_campos_condicionais():
    r = requests.get(f"{BASE}/motores/planejamento-empresario/esquema", headers=E["cli"], timeout=30)
    assert r.status_code == 200
    j = r.json()
    c = {x["id"]: x for x in j["campos"]}
    for k in ("orgao_publico", "rpps_trazer", "rpps_anos", "socio_sem_inss", "socio_remunerado", "socio_anos"):
        assert k in c, k
    assert set(c["rpps_trazer"]["se"]["orgao_publico"]) == {"rpps", "ambos"}
    assert set(c["rpps_anos"]["se"]["rpps_trazer"]) == {"sim", "parte"}
    assert c["socio_remunerado"]["se"] == {"socio_sem_inss": ["sim"]}
    assert c["socio_anos"]["se"] == {"socio_remunerado": ["sim"]}
    assert {o["v"] for o in c["orgao_publico"]["opcoes"]} >= {"nao", "rgps", "rpps", "ambos"}
    kinds = [d["kind"] for d in j["documentos"]]
    assert "dtc" in kinds and "ctc" in kinds
    assert j["como_obter"]["dtc"][0].startswith("O que é") and j["como_obter"]["ctc"][0].startswith("O que é")


# --- RGPS + RPPS (parte, 5 anos)
def test_planejamento_orgao_ambos_rpps_parte():
    j = rodar("planejamento-empresario", {**PLAN, "orgao_publico": "ambos", "rpps_trazer": "parte", "rpps_anos": 5})
    t = textos(j)
    assert "DTC" in t and "DTS" in t
    onde = [p["onde"] for p in j["roteiro"]]
    assert "RH da prefeitura ou órgão" in onde and "Instituto de previdência do servidor" in onde, onde
    ctc = next(p["texto"] for p in j["roteiro"] if p["onde"] == "Instituto de previdência do servidor")
    assert "CTC" in ctc and "5 anos" in ctc and "só dos" in ctc, ctc
    b = bloco(j, "Trazer o tempo do regime próprio vale a pena?")
    assert b and len(b["itens"]) >= 2, [x["titulo"] for x in j["blocos"]]
    print("RPPS bloco:", b["itens"])
    sem = rodar("planejamento-empresario", PLAN)
    # resultado principal não usa o tempo do RPPS: mesma data provável do cenário sem órgão público
    assert j["achados"][0]["texto"] == sem["achados"][0]["texto"] or j["resumo"] == sem["resumo"], (j["resumo"], sem["resumo"])
    g = bloco(j, GLOS)
    assert g and {"DTC", "CTC"} <= {i["rotulo"] for i in g["itens"]}


def test_planejamento_rpps_nao_trazer():
    j = rodar("planejamento-empresario", {**PLAN, "orgao_publico": "rpps", "rpps_trazer": "nao"})
    assert any(a["nivel"] == "ok" and "escolheu não trazer" in a["texto"] for a in j["achados"])
    assert not bloco(j, "Trazer o tempo do regime próprio vale a pena?")


# --- sócio sem INSS
def test_planejamento_socio_remunerado():
    j = rodar("planejamento-empresario", {**PLAN, "socio_sem_inss": "sim", "socio_remunerado": "sim", "socio_anos": 4})
    t = textos(j)
    assert "45-A" in t and "não presume" in t
    assert "não conta como carência" in t and "passivo" in t
    onde = [p["onde"] for p in j["roteiro"]]
    assert "Contabilidade" in onde
    b = bloco(j, "Tempo de sócio sem INSS: vale pagar o atrasado?")
    assert b, [x["titulo"] for x in j["blocos"]]
    print("SOCIO bloco:", b["itens"])
    sem = rodar("planejamento-empresario", PLAN)
    assert j["resumo"] == sem["resumo"], "resultado principal não deveria usar tempo de sócio não pago"


def test_planejamento_socio_nao_remunerado():
    j = rodar("planejamento-empresario", {**PLAN, "socio_sem_inss": "sim", "socio_remunerado": "nao"})
    assert any(a["nivel"] == "ok" and "não conta" in a["texto"] for a in j["achados"])
    assert not bloco(j, "Tempo de sócio sem INSS: vale pagar o atrasado?")


# --- glossário no fim de cada relatório
def _glos_ultimo(j, termos):
    assert j["blocos"][-1]["titulo"] == GLOS, [b["titulo"] for b in j["blocos"]]
    rot = {i["rotulo"] for i in j["blocos"][-1]["itens"]}
    for t in termos:
        assert any(t in r for r in rot), (t, rot)
    return rot


def test_glossario_planejamento():
    print(_glos_ultimo(rodar("planejamento-empresario", PLAN), ["Meu INSS", "Pró-labore"]))


def test_glossario_restituicao_teto():
    lin = [{"competencia": "01/2026", "tipo": "empregado", "vinculo": "A", "remuneracao": "8000", "descontado": "900"},
           {"competencia": "01/2026", "tipo": "empregado", "vinculo": "B", "remuneracao": "5000", "descontado": "500"}]
    print(_glos_ultimo(rodar("restituicao-teto", {"situacao_receita": "intimacao", "prazo_exigencia": "12/12/2026", "linhas": lin}), ["Teto"]))


def test_glossario_isencao_ir():
    ise = {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "2022-03-15",
           "linhas": [{"ano": 2022, "ir_retido": 6000, "rendimento": 60000}, {"ano": 2023, "ir_retido": 7000}]}
    print(_glos_ultimo(rodar("isencao-ir-doenca-grave", ise), ["DIRPF"]))


def test_glossario_enquadramento():
    import motores as M
    import enquadramento  # noqa: F401  registra o motor
    r = M.rodar("enquadramento", {"empresa": "TEST_ 199", "atividade": "servico_fator_r", "regime_atual": "simples", "receita_12m": 2000000, "folha_12m": 200000}, date.today())
    print(_glos_ultimo(r, ["Fator R", "DAS"]))


# --- seguir sem documento -> lembrete; upload do tipo faltante -> refaça
def test_semdocs_notificacao_e_upload():
    r = requests.post(f"{BASE}/servicos/planejamento-empresario/seguir-sem-docs", json={"aceito": True}, headers=E["cli"], timeout=30)
    assert r.status_code == 200, r.text
    falt = r.json()["faltando"]
    assert "cnis" in falt, falt
    n = requests.get(f"{BASE}/notifications", headers=E["cli"], timeout=30).json()
    lst = n if isinstance(n, list) else n.get("items") or n.get("notifications") or []
    assert any(x.get("title") == "Você seguiu sem alguns documentos" for x in lst), lst[:3]
    # CNIS só conta depois de lido: o envio não encerra o lembrete; um documento comum (carteira) encerra na hora
    up = requests.post(f"{BASE}/upload", headers=E["cli"], files={"file": ("TEST_199_cnis.pdf", b"%PDF-1.4 TEST", "application/pdf")}, data={"kind": "cnis"}, timeout=60)
    assert up.status_code == 200, up.text
    E["docs"].append(up.json()["doc_id"])
    import time
    time.sleep(3)
    a = DB.docs_aceites.find_one({"user_id": E["uid"], "slug": "planejamento-empresario"})
    assert "cnis" in a["faltando"], a["faltando"]
    DB.docs_aceites.update_one({"user_id": E["uid"], "slug": "planejamento-empresario"}, {"$addToSet": {"faltando": "ctps"}})
    up = requests.post(f"{BASE}/upload", headers=E["cli"], files={"file": ("TEST_199_ctps.pdf", b"%PDF-1.4 TEST", "application/pdf")}, data={"kind": "ctps"}, timeout=60)
    assert up.status_code == 200, up.text
    E["docs"].append(up.json()["doc_id"])
    time.sleep(3)
    a = DB.docs_aceites.find_one({"user_id": E["uid"], "slug": "planejamento-empresario"})
    assert "ctps" not in a["faltando"], a["faltando"]
    n = requests.get(f"{BASE}/notifications", headers=E["cli"], timeout=30).json()
    lst = n if isinstance(n, list) else n.get("items") or n.get("notifications") or []
    assert [x for x in lst if x.get("title") == "Documento recebido: refaça o resultado"], [x.get("title") for x in lst[:5]]
