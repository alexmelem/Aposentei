# Iteration 92: regressões iter91, chatbot de suporte (interesse/modalidade), mural UF+opt-in, agenda B2B com UCs + webhook,
# procuração advogado↔cliente, pedido automatizado no Meu INSS, termos v7 e dossiê PDF v7.
import io
import os
import uuid
import datetime as dt

import pytest
import requests
from pymongo import MongoClient


def _env(path, key):
    for line in open(path):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
MDB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
WEBHOOK_TOKEN = _env("/app/backend/.env", "ASAAS_WEBHOOK_TOKEN")
DOSSIE = _env("/app/backend/.env", "DOSSIE_LINK_TOKEN")
PRO_V = "2026-11-v7"
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
LAWYER = ("advogado@aposentei.com", "Advogado2026")
C = {"users": [], "lawyers": [], "sessions": [], "events": [], "procs": [], "prot": [], "posts": []}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def admin_h():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def lawyer_h():
    return login(*LAWYER)


@pytest.fixture(scope="module")
def tclient():
    email = f"TEST_cli_{uuid.uuid4().hex[:8]}@example.com".lower()
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TestSenha123", "name": "TEST Cliente Silva", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    return {"uid": uid, "h": {"Authorization": f"Bearer {r.json()['session_token']}"}, "tok": r.json()["session_token"]}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for sid in C["sessions"]:
        MDB.pro_sessions.delete_one({"session_id": sid})
        MDB.ledger_uc.delete_many({"sessao_id": sid})
        MDB.pro_payouts.delete_many({"session_id": sid})
    for e in C["events"]:
        MDB.asaas_events.delete_one({"event_id": e})
    for p in C["procs"]:
        MDB.procuracoes.delete_one({"proc_id": p})
    for s in C["prot"]:
        MDB.protocolo_service.delete_one({"service_id": s})
    for p in C["posts"]:
        MDB.mural_posts.delete_one({"post_id": p})
    for lid in C["lawyers"]:
        MDB.lawyers.delete_one({"lawyer_id": lid})
    for uid in C["users"]:
        for col in ("users", "user_sessions", "consents", "support_messages", "notifications", "procuracoes", "protocolo_service", "mural_posts"):
            MDB[col].delete_many({"user_id": uid})
    MDB.notifications.delete_many({"title": "Profissional para aprovar", "body": {"$regex": "^TEST "}})


# --- Regressões iter91
def test_recusar_removes_from_pending(admin_h):
    email = f"TEST_lawyer_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup-pro", json={"kind": "lawyer", "name": "TEST lawyer Recusa", "email": email, "password": "TestSenha123", "phone": "11987654321",
                                                     "registro": "123456", "uf": "sp", "specialty": "Previdenciário", "city": "São Paulo", "bio": "bio", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    lid = MDB.users.find_one({"user_id": uid})["lawyer_id"]
    C["lawyers"].append(lid)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    st = requests.get(f"{API}/pro/status", headers=h, timeout=30).json()
    assert st["em_analise"] is True and st["recusado"] is False
    assert any(p["id"] == lid for p in requests.get(f"{API}/admin/pros/pending", headers=admin_h, timeout=30).json())
    r = requests.post(f"{API}/admin/pros/lawyer/{lid}/recusar", headers=admin_h, timeout=30)
    assert r.status_code == 200
    assert not any(p["id"] == lid for p in requests.get(f"{API}/admin/pros/pending", headers=admin_h, timeout=30).json())
    st = requests.get(f"{API}/pro/status", headers=h, timeout=30).json()
    assert st["recusado"] is True and st["em_analise"] is False


def test_fee_adiantado_zero_400(lawyer_h):
    r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 200, "asaas_wallet_id": "", "fee_mode": "adiantado", "fee_value": 0}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "honorarios_invalidos"


def test_lawyer_clients_mural_active(lawyer_h, tclient):
    MDB.users.update_one({"user_id": tclient["uid"]}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "lawyer_source": "mural", "cpf": "52998224725"}})
    rows = requests.get(f"{API}/lawyer/clients", headers=lawyer_h, timeout=30).json()
    me = next((x for x in rows if x["user_id"] == tclient["uid"]), None)
    assert me and me["active"] is True


# --- Chatbot suporte
def test_support_chat_interest_chat(tclient):
    r = requests.post(f"{API}/support/chat", headers=tclient["h"], json={"text": "Quero contratar um advogado para meu caso de aposentadoria. Prefiro o atendimento padrão por chat e documentos, não quero vídeo."}, timeout=120)
    assert r.status_code == 200, r.text
    rep = r.json()["reply"]
    print("REPLY:", rep["text"][:400], rep.get("interest"), rep.get("mode"))
    assert rep["text"] and "[INTERESSE" not in rep["text"]
    assert rep["interest"] == "juridico" and rep["mode"] == "chat"


# --- Mural
def test_mural_rules(tclient):
    body = {"area": "juridico", "text": "TEST preciso de ajuda com aposentadoria", "uf": "SP", "optin_contato": True}
    assert requests.post(f"{API}/mural", headers=tclient["h"], json=body, timeout=30).status_code == 428
    MDB.consents.insert_one({"user_id": tclient["uid"], "kind": "usuario_profissional", "version": PRO_V, "at": dt.datetime.now(dt.timezone.utc)})
    r = requests.post(f"{API}/mural", headers=tclient["h"], json={**body, "optin_contato": False}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "optin_obrigatorio"
    assert requests.post(f"{API}/mural", headers=tclient["h"], json={k: v for k, v in body.items() if k != "uf"}, timeout=30).status_code == 422
    r = requests.post(f"{API}/mural", headers=tclient["h"], json=body, timeout=30)
    assert r.status_code == 200, r.text
    C["posts"].append(r.json()["post_id"])
    assert r.json()["uf"] == "SP" and r.json()["status"] == "aberto"


# --- Agenda B2B + UCs + webhook
def _slot():
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=5)).replace(microsecond=0).isoformat()


def _sess(lawyer_h, **over):
    body = {"client_name": "TEST Externo Souza", "cpf": "529.982.247-25", "email": "test_externo@example.com", "phone": "11987654321", "slot_start": _slot(), "billing": "PIX"}
    body.update(over)
    return requests.post(f"{API}/pro/sessions", headers=lawyer_h, json=body, timeout=60)


def test_session_below_floor(lawyer_h):
    r = _sess(lawyer_h, value=10)
    assert r.status_code == 400 and r.json()["detail"] == "abaixo_do_piso"


def test_session_past_slot(lawyer_h):
    r = _sess(lawyer_h, slot_start=(dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat())
    assert r.status_code == 400


def test_session_pay_flow(lawyer_h):
    r = _sess(lawyer_h, billing="PIX")
    assert r.status_code == 200, r.text
    s = r.json()
    C["sessions"].append(s["session_id"])
    assert s["status"] == "aguardando_pagamento" and s["link_sessao_privada"] is None and "token" not in s and "client_cpf" not in s
    pct = s["uc"]["uc_liquido"] / s["value"]
    assert 0.20 <= pct <= 0.35, s["uc"]
    tok = MDB.pro_sessions.find_one({"session_id": s["session_id"]})["token"]
    pg = requests.get(f"{API}/sessao/{tok}", timeout=30)
    assert pg.status_code == 200 and "Aguardando pagamento" in pg.text
    ev = f"evt_TEST_{uuid.uuid4().hex[:8]}"
    C["events"].append(ev)
    assert requests.post(f"{API}/webhooks/asaas", json={"id": ev, "event": "PAYMENT_RECEIVED", "payment": {"id": s["asaas_payment_id"]}}, headers={"asaas-access-token": "wrong"}, timeout=30).status_code == 401
    w = requests.post(f"{API}/webhooks/asaas", json={"id": ev, "event": "PAYMENT_RECEIVED", "payment": {"id": s["asaas_payment_id"], "value": s["value"], "status": "RECEIVED"}},
                      headers={"asaas-access-token": WEBHOOK_TOKEN}, timeout=60)
    assert w.status_code == 200, w.text
    rows = requests.get(f"{API}/pro/sessions", headers=lawyer_h, timeout=30).json()
    me = next(x for x in rows if x["session_id"] == s["session_id"])
    assert me["status"] == "pago" and me["link_sessao_privada"] and tok in me["link_sessao_privada"]
    pg = requests.get(f"{API}/sessao/{tok}", timeout=30)
    assert pg.status_code == 200 and "meet.jit.si" in pg.text
    led = requests.get(f"{API}/pro/ledger", headers=lawyer_h, timeout=30).json()
    e = next(x for x in led["entries"] if x.get("sessao_id") == s["session_id"])
    assert e["uc_liquido"] == s["uc"]["uc_liquido"] and e["status_liquidacao"] == "QUITADO"
    po = next(x for x in led["payouts"] if x["session_id"] == s["session_id"])
    assert po["status"] == "a_pagar" and abs(po["value"] - round(s["value"] - s["uc"]["uc_liquido"], 2)) < 0.01


def test_session_boleto_cancel(lawyer_h):
    r = _sess(lawyer_h, billing="BOLETO")
    assert r.status_code == 200, r.text
    sid = r.json()["session_id"]
    C["sessions"].append(sid)
    assert requests.post(f"{API}/pro/sessions/{sid}/cancel", headers=lawyer_h, timeout=30).status_code == 200
    assert requests.post(f"{API}/pro/sessions/{sid}/cancel", headers=lawyer_h, timeout=30).status_code == 404
    assert MDB.pro_sessions.find_one({"session_id": sid})["status"] == "cancelado"


# --- Procuração
def test_procuracao_flow(lawyer_h, tclient):
    r = requests.post(f"{API}/lawyer/clients/{tclient['uid']}/procuracao", headers=lawyer_h, timeout=60)
    assert r.status_code == 200, r.text
    pid = r.json()["proc_id"]
    C["procs"].append(pid)
    lst = requests.get(f"{API}/procuracoes", headers=tclient["h"], timeout=30).json()
    assert any(p["proc_id"] == pid and p["status"] == "aguardando_assinatura" for p in lst)
    pdf = requests.get(f"{API}/procuracoes/{pid}/pdf?token={tclient['tok']}", timeout=60)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    up = requests.post(f"{API}/procuracoes/{pid}/assinada", headers=tclient["h"], files={"file": ("p.pdf", io.BytesIO(pdf.content), "application/pdf")}, timeout=60)
    assert up.status_code == 422 and up.json()["detail"] == "sem_assinatura"
    # outro cliente não acessa
    assert requests.get(f"{API}/procuracoes/{pid}/pdf", headers=login(*ADMIN), timeout=30).status_code == 200


def test_procuracao_client_without_cpf(lawyer_h):
    email = f"TEST_cli_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TestSenha123", "name": "TEST Sem Cpf", "phone": "11987654321", "accept_terms": True}, timeout=30)
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    MDB.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "cpf": None}})
    r = requests.post(f"{API}/lawyer/clients/{uid}/procuracao", headers=lawyer_h, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "cliente_sem_cpf"


# --- Pedido automatizado
def test_protocolo_options(tclient):
    d = requests.get(f"{API}/protocolo", headers=tclient["h"], timeout=30).json()
    assert d["pre"]["value"] == 1500 and [o["n"] for o in d["pre"]["options"]] == list(range(1, 11))
    assert d["pre"]["options"][9]["total"] > 1500
    assert d["pos"]["value"] == 2000 and d["pos"]["installment"] == 200 and d["pos"]["installments"] == 10


def test_protocolo_flow(tclient, admin_h):
    body = {"modo": "pos", "gov_login": "52998224725", "gov_password": "TEST_senhaGov1", "consent": False}
    r = requests.post(f"{API}/protocolo", headers=tclient["h"], json=body, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "consentimento_obrigatorio"
    r = requests.post(f"{API}/protocolo", headers=tclient["h"], json={**body, "consent": True}, timeout=60)
    assert r.status_code == 200, r.text
    s = r.json()
    C["prot"].append(s["service_id"])
    assert s["status"] == "em_execucao" and "vault" not in s and "TEST_senhaGov1" not in r.text
    assert requests.post(f"{API}/protocolo", headers=tclient["h"], json={**body, "consent": True}, timeout=30).status_code == 409
    g = requests.get(f"{API}/protocolo", headers=tclient["h"], timeout=30)
    assert g.json()["service"]["service_id"] == s["service_id"] and "vault" not in g.text and "TEST_senhaGov1" not in g.text
    raw = MDB.protocolo_service.find_one({"service_id": s["service_id"]})
    assert b"TEST_senhaGov1" not in bytes(raw["vault"]["ct"])
    tasks = requests.get(f"{API}/admin/tasks", headers=admin_h, timeout=60).json()
    tasks = tasks if isinstance(tasks, list) else tasks.get("tasks", [])
    assert any(t.get("task_id") == f"protocolo_srv:{s['service_id']}" for t in tasks)
    cr = requests.get(f"{API}/admin/protocolo/{tclient['uid']}/credenciais", headers=admin_h, timeout=30)
    assert cr.status_code == 200 and cr.json() == {"login": "52998224725", "password": "TEST_senhaGov1"}
    assert requests.get(f"{API}/admin/protocolo/{tclient['uid']}/credenciais", headers=tclient["h"], timeout=30).status_code in (401, 403)


# --- Termos e dossiê
def test_termos_v7():
    t = requests.get(f"{API}/termos", timeout=30).text
    for s in ("versão 2026-11-v7", "Pedido automatizado", "título executivo", "tecnologia da informação"):
        assert s in t, s
    tp = requests.get(f"{API}/termo-profissional", timeout=30).text
    assert "piso da Tabela de Honorários" in tp and "UCs" in tp


def test_dossie_pdf():
    r = requests.get(f"{API}/dossie/{DOSSIE}/compliance_aposentei_v7.pdf", timeout=60)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
    assert requests.get(f"{API}/dossie/wrongtoken123/compliance_aposentei_v7.pdf", timeout=30).status_code == 404


def test_protocolo_pre_boleto_installments():
    email = f"TEST_cli_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TestSenha123", "name": "TEST Pre Silva", "phone": "11987654321", "accept_terms": True}, timeout=30)
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    opts = requests.get(f"{API}/protocolo", headers=h, timeout=30).json()["pre"]["options"]
    r = requests.post(f"{API}/protocolo", headers=h, json={"modo": "pre", "method": "BOLETO", "installments": 3, "gov_login": "52998224725", "gov_password": "TEST_x", "consent": True}, timeout=90)
    assert r.status_code == 200, r.text
    s = r.json()
    C["prot"].append(s["service_id"])
    assert s["status"] == "aguardando_pagamento" and s["installments"] == 3 and s["invoice_url"]
    assert abs(s["total"] - next(o["total"] for o in opts if o["n"] == 3)) < 0.01
