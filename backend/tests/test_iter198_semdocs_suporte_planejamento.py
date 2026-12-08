"""Iter198: chat de suporte sem serviços encerrados, linguagem simples no planejamento, seguir sem documento não essencial.
Dados TEST_ criados (servico_pedidos, docs_aceites, motor_resultados, support_messages) são apagados por id no final."""
import os
import re
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
E = {"peds": [], "rids": [], "msgs": []}


def _strs(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _strs(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strs(v)


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    E["cli"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["uid"] = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    E["t0"] = datetime.now(timezone.utc)

    pre = DB.docs_aceites.count_documents({"user_id": E["uid"]})
    assert pre == 0, "cliente já tinha aceite; teste não pode sobrescrever"
    for slug in ("planejamento-empresario", "relatorio-caso-especial"):
        pid = f"sp_TEST198_{uuid.uuid4().hex[:6]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid"], "slug": slug, "nome": f"TEST_ {slug}", "centavos": 0, "forma": "PIX",
                                       "periodicidade": None, "status": "pago", "created_at": datetime.now(timezone.utc), "isento": True})
        E["peds"].append(pid)
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": E["peds"]}})
    DB.docs_aceites.delete_many({"user_id": E["uid"], "slug": {"$in": ["planejamento-empresario", "relatorio-caso-especial"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": E["rids"]}})
    DB.lembretes_planejamento.delete_many({"user_id": E["uid"], "cliente": {"$regex": "^TEST_ 198"}})
    DB.support_messages.delete_many({"message_id": {"$in": E["msgs"]}})
    DB.notifications.delete_many({"user_id": E["uid"], "title": "Você seguiu sem alguns documentos", "created_at": {"$gte": E.get("t0") or datetime.now(timezone.utc)}})  # iter199: seguir-sem-docs agora notifica


# --- chat de suporte: serviços encerrados
PROIBIDO = re.compile(r"(acesse|use|abra|toque).{0,30}(mural|apoio jur[ií]dico)|advogad[oa]s? (do app|conveniad|parceir|cadastrad)|m[eé]dic[oa]s? (do app|cadastrad|parceir)|agend\w+ (sua |uma )?consulta", re.I)


@pytest.mark.parametrize("pergunta", ["Quero contratar um advogado pelo mural", "Tem consulta médica no app?"])
def test_support_chat_servicos_encerrados(pergunta):
    r = requests.post(f"{BASE}/support/chat", headers=E["cli"], json={"text": pergunta}, timeout=90)
    assert r.status_code == 200, r.text
    j = r.json()
    E["msgs"] += [j["user"]["message_id"]] + ([j["reply"]["message_id"]] if j.get("reply") else [])
    assert j.get("reply"), "IA não respondeu (equipe na conversa?)"
    txt = j["reply"]["text"]
    print("RESPOSTA:", txt)
    assert re.search(r"encerrad|não (existe|temos|oferece|tem)|não há|deixou de|não \w+ mais", txt, re.I), txt
    assert not PROIBIDO.search(txt), txt


# --- esquema do planejamento em linguagem simples
def test_esquema_planejamento_simples():
    r = requests.get(f"{BASE}/motores/planejamento-empresario/esquema", headers=E["cli"], timeout=30)
    assert r.status_code == 200
    j = r.json()
    assert "instrucao" not in j and "docs" not in j
    tab = {c["id"]: c for c in j["tabela"]}
    assert tab["especial"]["rotulo"].startswith("Trabalho com risco à saúde?")
    assert tab["ppp"]["rotulo"] == "Formulário da empresa sobre os riscos (PPP)" and tab["ppp"]["se"] == {"especial": ["sim"]}
    assert tab["no_cnis"]["rotulo"] == "Aparece no extrato do INSS (CNIS)?"
    assert j["tabela_titulo"] == "Seus empregos"
    assert j["como_obter"]["ppp"][0].startswith("O que é")
    alltxt = " ".join(_strs(j)).lower()
    for termo in ("agente nocivo", "especial = sim", "em 'linhas'", "deixe ppp vazio"):
        assert termo not in alltxt, termo


# --- resultado com emprego especial sem PPP
def test_resultado_planejamento_sem_ppp():
    dados = {"cliente": "TEST_ 198 Empresario", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "objetivo": "maior", "forma": "autonomo",
             "linhas": [{"empresa": "TEST_Metal", "inicio": "01/01/1990", "fim": "31/12/2004", "funcao": "TEST_Soldador", "especial": "sim", "no_cnis": "sim", "ppp": "sem"}]}
    r = requests.post(f"{BASE}/motores/planejamento-empresario", headers=E["cli"], json={"dados": dados}, timeout=90)
    assert r.status_code == 200, r.text
    j = r.json()
    if j.get("rid"):
        E["rids"].append(j["rid"])
    txt = " ".join(_strs(j))
    assert "trabalho com risco à saúde" in txt
    tit = [b.get("titulo") for b in j.get("blocos", [])] + [j.get("comp_esp", {}).get("titulo") if isinstance(j.get("comp_esp"), dict) else None]
    assert "Com e sem o tempo de trabalho com risco" in txt, tit
    for termo in ("agente nocivo", "especial = sim", "instrucao"):
        assert termo not in txt.lower(), termo


# --- página do serviço: exigências com essencial e seguir sem documentos
def _pag(slug):
    r = requests.get(f"{BASE}/servicos/{slug}/pagina", headers=E["cli"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def test_pagina_exigencias_essencial_e_aviso():
    p = _pag("planejamento-empresario")
    assert p["liberado"] is True
    assert all("essencial" in x for x in p["exigencias"])
    assert p["aviso_sem_docs"] and "distorcido" in p["aviso_sem_docs"]
    cnis = next(x for x in p["exigencias"] if x["kind"] == "cnis")
    assert cnis["obrigatorio"] and not cnis["essencial"] and not cnis["enviado"]
    assert p["pronto"] is False and p["aceite_sem_docs"] is None


def test_seguir_sem_docs_aceito_false_400():
    r = requests.post(f"{BASE}/servicos/planejamento-empresario/seguir-sem-docs", headers=E["cli"], json={"aceito": False}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "aceite_obrigatorio"


def test_seguir_sem_docs_ok_pronto():
    r = requests.post(f"{BASE}/servicos/planejamento-empresario/seguir-sem-docs", headers=E["cli"], json={"aceito": True}, timeout=30)
    assert r.status_code == 200 and r.json()["ok"] and "cnis" in r.json()["faltando"]
    p = _pag("planejamento-empresario")
    assert p["pronto"] is True and p["aceite_sem_docs"]["faltando"] == ["cnis"]


def test_seguir_sem_docs_essencial_400():
    p = _pag("relatorio-caso-especial")
    cnis = next(x for x in p["exigencias"] if x["kind"] == "cnis")
    assert cnis["essencial"] and not cnis["enviado"] and p["pronto"] is False
    r = requests.post(f"{BASE}/servicos/relatorio-caso-especial/seguir-sem-docs", headers=E["cli"], json={"aceito": True}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "documento_essencial"
    assert DB.docs_aceites.count_documents({"user_id": E["uid"], "slug": "relatorio-caso-especial"}) == 0


def test_seguir_sem_docs_sem_auth_401():
    r = requests.post(f"{BASE}/servicos/planejamento-empresario/seguir-sem-docs", json={"aceito": True}, timeout=30)
    assert r.status_code in (401, 403)
