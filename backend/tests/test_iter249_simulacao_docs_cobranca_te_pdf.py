# Iter249: cobrança de 1 crédito de IA em /simulacao/consumidor/documentos (assinante PF, idempotente), /tempo manual sem custo,
# SD-01 sem docs e PDFs do tempo especial (TE-03 quando não pronto, 200 quando pronto, threadpool sem travar o backend).
# Cria só dados TEST_ direto no banco (documento com leitura em cache: nenhuma chamada real de IA) e apaga por id no fim.
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CLEAN = {"users": [], "offices": [], "te": [], "docs": [], "pedidos": []}


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def inicio_mes():
    b = now() - timedelta(hours=3)
    return datetime(b.year, b.month, 1, 3, tzinfo=timezone.utc)


def mk_user(tag, role="user"):
    uid = f"TEST_u249{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It249 {tag}", "role": role, "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def pedido(uid, slug, **extra):
    pid = "TEST_ped249_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "status": "pago", "paid_at": now(), "created_at": now(), **extra})
    CLEAN["pedidos"].append(pid)


def doc_cnis(uid):
    did = "TEST_doc249_" + uuid.uuid4().hex[:8]
    db.documents.insert_one({"doc_id": did, "user_id": uid, "kind": "cnis", "deleted_at": None, "created_at": now(), "storage_path": "TEST/none",
                             "content_type": "application/pdf",
                             "leitura_sim": {"nascimento": "01/01/1965", "sexo": "M",
                                             "vinculos": [{"empregador": "TEST_ Empresa A", "inicio": "01/01/1990", "fim": "31/12/2009", "ultima": "12/2009"}],
                                             "remuneracoes": [{"competencia": "01/2000", "valor": 2000.0}]}})
    CLEAN["docs"].append(did)
    return did


def pf_assinante(tag):
    uid, tok = mk_user(tag)
    pedido(uid, "ilimitado-consumidor", plano="ilim_consumidor", pago_ate=now() + timedelta(days=30))
    # serviço liberado pelo plano neste mês (como o /usar-ilimitado faz)
    db.ilim_pf_usos.insert_one({"user_id": uid, "slug": "simulacao-beneficio", "mes": inicio_mes(), "creditos": 1, "at": now(), "office_id": None})
    return uid, tok


def leituras(uid):
    return list(db.ilim_pf_usos.find({"user_id": uid, "slug": {"$regex": "^leitura:"}}, {"_id": 0}))


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for d in CLEAN["docs"]:
        db.documents.delete_one({"doc_id": d})
    for p in CLEAN["pedidos"]:
        db.servico_pedidos.delete_one({"pedido_id": p})
    for t in CLEAN["te"]:
        db.tempo_especial.delete_one({"te_id": t})
    for oid in CLEAN["offices"]:
        for c in ("offices", "office_members", "tempo_especial"):
            db[c].delete_many({"office_id": oid})
    for uid in CLEAN["users"]:
        for c in ("ilim_pf_usos", "simulacoes", "notifications", "ai_custos", "acesso_sessoes"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


# ---- simulação: leitura dos documentos cobra 1 crédito de IA (assinante PF) e não cobra 2x
def test_documentos_cobra_1_credito_e_idempotente():
    uid, tok = pf_assinante("pf")
    doc_cnis(uid)
    u0 = requests.get(f"{API}/servicos/ilimitado/uso", headers=H(tok), timeout=30)
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert j["tempo"]["cnis"]["tc"] > 0 and j["vinculos"][0]["empregador"] == "TEST_ Empresa A"
    ls = leituras(uid)
    assert len(ls) == 1 and ls[0]["creditos"] == 1, ls
    r2 = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60)
    assert r2.status_code == 200
    assert len(leituras(uid)) == 1, "mesmos documentos cobraram 2x"
    print("uso endpoint status", u0.status_code)


def test_documentos_novo_doc_cobra_de_novo():
    uid, tok = pf_assinante("pf2")
    doc_cnis(uid)
    assert requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60).status_code == 200
    doc_cnis(uid)  # outro CNIS (mais recente) = outra leitura
    assert requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60).status_code == 200
    assert len(leituras(uid)) == 2


def test_documentos_sem_credito_402_mo07():
    uid, tok = pf_assinante("pf0")
    doc_cnis(uid)
    db.ilim_pf_usos.insert_one({"user_id": uid, "slug": "TEST_gasto", "mes": inicio_mes(), "creditos": 999, "at": now(), "office_id": None})
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60)
    assert r.status_code == 402, r.text[:200]
    assert r.json()["detail"]["codigo"] == "MO-07"


def test_documentos_avulso_sem_assinatura_nao_cobra():
    uid, tok = mk_user("avul")
    pedido(uid, "simulacao-beneficio")
    doc_cnis(uid)
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60)
    assert r.status_code == 200, r.text[:200]
    assert leituras(uid) == []


def test_documentos_sem_docs_sd01():
    uid, tok = pf_assinante("pfsd")
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "SD-01", r.text[:200]
    assert leituras(uid) == []


def test_tempo_manual_sem_custo_e_persistido():
    uid, tok = pf_assinante("man")
    body = {"vinculos": [{"empregador": "TEST_ Empresa X", "inicio": "2000-01-01", "fim": "2009-12-31", "fonte": "manual"}]}
    r = requests.post(f"{API}/simulacao/consumidor/tempo", json=body, headers=H(tok), timeout=30)
    assert r.status_code == 200, r.text[:200]
    assert 119 <= r.json()["tc"] <= 121, r.json()  # tc em meses (10 anos)
    assert leituras(uid) == []
    s = db.simulacoes.find_one({"user_id": uid}, {"_id": 0})
    assert s and s["leitura"]["vinculos"][0]["empregador"] == "TEST_ Empresa X"
    bad = requests.post(f"{API}/simulacao/consumidor/tempo", json={"vinculos": [{"empregador": "X", "inicio": "2010-01-01", "fim": "2009-01-01"}]}, headers=H(tok), timeout=30)
    assert bad.status_code == 422 and bad.json()["detail"]["codigo"] == "SD-03"


def test_tempo_manual_sem_pagamento_402():
    _, tok = mk_user("man402")
    r = requests.post(f"{API}/simulacao/consumidor/tempo", json={"vinculos": []}, headers=H(tok), timeout=30)
    assert r.status_code == 402


# ---- PDF do tempo especial: 409 TE-03 quando não pronto, 200 quando pronto, sem travar o backend
def te(uid, status, office_id=None):
    tid = "TEST_te249_" + uuid.uuid4().hex[:8]
    res = {"segurado": "TEST_ Fulano", "conclusao": {"possibilidade": "alta", "tempo_especial": "10 anos", "fundamento": "TEST_"},
           "itens": [{"requisito": "PPP", "documento": "PPP", "base_legal": "Lei 8.213", "situacao": "ok", "detalhe": "TEST_"}], "aviso": "TEST_"} if status == "pronto" else None
    db.tempo_especial.insert_one({"te_id": tid, "user_id": uid, "office_id": office_id, "status": status, "documentos": {"cnis": 1, "ppp": 1},
                                  "resultado": res, "created_at": now()})
    CLEAN["te"].append(tid)
    return tid


def test_te_consumidor_pdf_409_e_200():
    uid, tok = mk_user("tepdf")
    t1 = te(uid, "processando")
    r = requests.get(f"{API}/tempo-especial/consumidor/{t1}/pdf", headers=H(tok), timeout=30)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TE-03", r.text[:200]
    t2 = te(uid, "pronto")
    r2 = requests.get(f"{API}/tempo-especial/consumidor/{t2}/pdf", headers=H(tok), timeout=60)
    assert r2.status_code == 200 and r2.content[:4] == b"%PDF", r2.text[:200]
    _, tok2 = mk_user("tepdfiso")
    assert requests.get(f"{API}/tempo-especial/consumidor/{t2}/pdf", headers=H(tok2), timeout=30).status_code == 404


def test_te_office_pdf_409_e_200():
    uid, tok = mk_user("teof")
    oid = "TEST_of249_" + uuid.uuid4().hex[:8]
    db.offices.insert_one({"office_id": oid, "name": "TEST_ esc 249", "kind": "escritorio", "owner_user_id": uid, "active": True, "created_at": now()})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now()})
    CLEAN["offices"].append(oid)
    t1 = te(uid, "processando", oid)
    r = requests.get(f"{API}/office/tempo-especial/{t1}/pdf", headers=H(tok), timeout=30)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TE-03", r.text[:200]
    t2 = te(uid, "pronto", oid)
    # vários PDFs ao mesmo tempo + health: o backend continua respondendo
    with ThreadPoolExecutor(6) as ex:
        fs = [ex.submit(requests.get, f"{API}/office/tempo-especial/{t2}/pdf", headers=H(tok), timeout=60) for _ in range(5)]
        h = ex.submit(requests.get, f"{API}/", timeout=30)
        res = [f.result() for f in fs]
    assert all(x.status_code == 200 and x.content[:4] == b"%PDF" for x in res), [x.status_code for x in res]
    assert h.result().status_code < 500
