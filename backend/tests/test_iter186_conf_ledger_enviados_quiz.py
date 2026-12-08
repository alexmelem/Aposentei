"""Iter186: (1) conferência via pedido pago NÃO grava CONSUMO_CONFERENCIA; sem pedido (crédito avulso) grava.
(2) CNIS/PPP sem leitura (analysis nulo) não contam como enviados em /servicos/{slug}/pagina nem em /conference/requirements.
(3) Slugs do QuizPerfil existem no /api/catalogo de cada perfil.
Usuário TEST_ criado aqui (JWT assinado). Apaga tudo ao final."""
import os
import re
import time
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
QUIZ = "/app/frontend/src/components/home/QuizPerfil.tsx"


@pytest.fixture(scope="module")
def tu():
    uid = "TEST_u186_" + uuid.uuid4().hex[:8]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ Iter186", "role": "user", "created_at": datetime.now(timezone.utc)})
    now = int(datetime.now(timezone.utc).timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": now, "exp": now + 3600}, os.environ["JWT_SECRET"], algorithm=os.environ.get("JWT_ALG", "HS256"))
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    yield {"uid": uid, "s": s}
    time.sleep(2)
    for c in ("servico_pedidos", "documents", "conferences", "credit_ledger", "ilim_pf_usos", "notifications", "motor_resultados", "triages",
              "conferencias_motor", "ai_custos"):
        db[c].delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


def _doc(uid, kind, analysis):
    did = "TEST_doc186_" + uuid.uuid4().hex[:6]
    db.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None,
                             "analysis": analysis, "created_at": datetime.now(timezone.utc)})
    return did


def _pagina(tu, slug="relatorio-caso-especial"):
    r = tu["s"].get(f"{BASE}/api/servicos/{slug}/pagina")
    assert r.status_code == 200, r.text
    return r.json()


# --- Bug 2: CNIS/PPP sem leitura não contam
def test_pagina_cnis_ppp_sem_leitura_nao_enviado(tu):
    _doc(tu["uid"], "cnis", None)
    _doc(tu["uid"], "ppp", "")
    d = _pagina(tu)
    assert "cnis" not in d["enviados"] and "ppp" not in d["enviados"], d["enviados"]
    for e in d["exigencias"]:
        if e["kind"] in ("cnis", "ppp"):
            assert e["enviado"] is False, e
    assert d["pronto"] is False


def test_requirements_sem_leitura(tu):
    db.triages.insert_one({"triage_id": "TEST_tr186_" + uuid.uuid4().hex[:6], "user_id": tu["uid"], "answers": {"trabalho_perigoso": True},
                           "recommended_benefit": "aposentadoria_especial", "created_at": datetime.now(timezone.utc)})
    r = tu["s"].get(f"{BASE}/api/conference/requirements")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["need_cnis"] is True and d["need_ppp"] is True
    assert d["has_cnis"] is False and d["has_ppp"] is False
    assert set(d["missing"]) == {"cnis", "ppp"}


def test_conference_sem_leitura_400(tu):
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 400 and r.json()["detail"] == "sem_cnis_ppp", r.text


def test_outro_kind_sem_leitura_conta(tu):
    # documentos que não são CNIS/PPP continuam contando sem leitura
    _doc(tu["uid"], "rg", None)
    assert "rg" in _pagina(tu)["enviados"]


def test_com_leitura_conta(tu):
    db.documents.update_many({"user_id": tu["uid"], "kind": {"$in": ["cnis", "ppp"]}},
                             {"$set": {"analysis": "CNIS/PPP de teste: vínculo Empresa X 01/2000 a 12/2010, ruído 90 dB."}})
    d = _pagina(tu)
    assert "cnis" in d["enviados"] and "ppp" in d["enviados"]
    assert all(e["enviado"] for e in d["exigencias"] if e["kind"] in ("cnis", "ppp"))
    r = tu["s"].get(f"{BASE}/api/conference/requirements").json()
    assert r["has_cnis"] and r["has_ppp"] and r["missing"] == []


def _esperar(tu, conf_id, limite=180):
    t0 = time.time()
    while time.time() - t0 < limite:
        c = db.conferences.find_one({"conf_id": conf_id}, {"_id": 0, "status": 1})
        if c and c["status"] != "processando":
            return c["status"]
        time.sleep(5)
    return "timeout"


# --- Bug 1: via pedido não grava CONSUMO_CONFERENCIA; via crédito grava
def test_conf_via_pedido_sem_ledger(tu):
    pid = "TEST_sp186_" + uuid.uuid4().hex[:6]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": tu["uid"], "slug": "relatorio-caso-especial", "status": "pago", "centavos": 100,
                                   "created_at": datetime.now(timezone.utc)})
    db.users.update_one({"user_id": tu["uid"]}, {"$set": {"ai_credits": 0}})
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 202, r.text
    cid = r.json()["conf_id"]
    st = _esperar(tu, cid)
    print("status via pedido:", st)
    assert st == "pronto", st
    assert db.conferences.find_one({"conf_id": cid})["via"] is not None
    assert db.credit_ledger.count_documents({"user_id": tu["uid"], "kind": "CONSUMO_CONFERENCIA", "ref": cid}) == 0
    assert int(db.servico_pedidos.find_one({"pedido_id": pid})["conferencias_usadas"]) == 1
    db.servico_pedidos.delete_one({"pedido_id": pid})


def test_conf_via_credito_grava_ledger(tu):
    db.users.update_one({"user_id": tu["uid"]}, {"$set": {"ai_credits": 1}})
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 202, r.text
    cid = r.json()["conf_id"]
    st = _esperar(tu, cid)
    print("status via crédito:", st)
    assert st == "pronto", st
    assert db.conferences.find_one({"conf_id": cid}).get("via") is None
    e = db.credit_ledger.find_one({"user_id": tu["uid"], "kind": "CONSUMO_CONFERENCIA", "ref": cid})
    assert e and e["qty"] == -1 and e["status"] == "debitado"
    assert db.users.find_one({"user_id": tu["uid"]})["ai_credits"] == 0


def test_credits_historico_sem_debito_incluida(tu):
    r = tu["s"].get(f"{BASE}/api/credits")
    assert r.status_code == 200
    txt = r.text
    # só a conferência paga com crédito deve aparecer como consumo
    assert db.credit_ledger.count_documents({"user_id": tu["uid"], "kind": "CONSUMO_CONFERENCIA"}) == 1, txt[:500]


# --- QuizPerfil: todos os slugs indicados existem no catálogo do perfil
@pytest.mark.parametrize("perfil", ["consumidor", "escritorio", "contabil", "empresa"])
def test_quiz_slugs_no_catalogo(perfil):
    src = open(QUIZ, encoding="utf-8").read()
    bloco = src.split(f"  {perfil}: {{", 1)[1]
    fim = re.search(r"\n  (escritorio|contabil|empresa): \{|\n\};", bloco)
    bloco = bloco[: fim.start()] if fim else bloco
    slugs = set(re.findall(r'\[\s*"[^"]+",\s*"([a-z0-9-]+)"\]', bloco))
    assert slugs, "nenhum slug encontrado"
    r = requests.get(f"{BASE}/api/catalogo", params={"perfil": perfil})
    assert r.status_code == 200, r.text
    cat = {i["slug"] for i in r.json().get("itens") or []}
    falta = sorted(slugs - cat)
    print(perfil, "slugs:", sorted(slugs), "faltando:", falta)
    assert not falta, f"{perfil}: slugs do quiz fora do catálogo: {falta}"
