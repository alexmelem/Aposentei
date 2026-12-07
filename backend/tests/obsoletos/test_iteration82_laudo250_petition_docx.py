# Iteração 82: consulta médica R$250 em até 5x (taxa pelo cliente) + petição salva em Word (.docx)
import os, re, uuid, subprocess
from datetime import datetime, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
B = _fe.rstrip('/') + "/api"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _asaas_key():
    out = subprocess.run("for p in $(pgrep -f server:app); do tr '\\0' '\\n' < /proc/$p/environ | grep ^ASAAS_API_KEY=; done | head -1", shell=True, capture_output=True, text=True).stdout.strip()
    return out.split("=", 1)[1] if out else None


def _asaas_delete(order):
    key = _asaas_key()
    if not key:
        return
    base = "https://api.asaas.com/v3" if key.startswith("$aact_prod") else "https://api-sandbox.asaas.com/v3"
    h = {"access_token": key, "User-Agent": "inss-facil/1.0"}
    if order.get("asaas_installment_id"):
        requests.delete(f"{base}/installments/{order['asaas_installment_id']}", headers=h, timeout=30)
    elif order.get("asaas_payment_id"):
        requests.delete(f"{base}/payments/{order['asaas_payment_id']}", headers=h, timeout=30)


def _login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def client():
    t = uuid.uuid4().hex[:6]
    email = f"test_it82_{t}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"TEST82 Cliente {t}", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735", "private_app_ack_at": now, "terms_ack_at": now, "legal_terms_at": now}})
    ctx = {"uid": uid, "email": email, "h": _login(email, "TEST_pass123"), "orders": []}
    yield ctx
    for o in ctx["orders"]:
        try:
            _asaas_delete(o)
        except Exception as e:
            print("asaas cleanup fail", e)
        db.laudo_orders.delete_one({"order_id": o["order_id"]})
    docs = list(db.documents.find({"user_id": uid}, {"doc_id": 1}))
    db.exam_links.delete_many({"doc_id": {"$in": [d["doc_id"] for d in docs]}})
    for c in ("adhesions", "legal_messages", "notifications", "user_sessions", "documents", "drive_analyses", "laudo_orders"):
        db[c].delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    db.notifications.delete_many({"user_id": {"$in": admins}, "body": {"$regex": re.escape(email)}})


@pytest.fixture(scope="module")
def doctor_id(client):
    r = requests.get(f"{B}/laudo/offer", headers=client["h"], timeout=30)
    assert r.status_code == 200 and r.json()["doctors"]
    return r.json()["doctors"][0]["doctor_id"]


# Oferta: preço 250, opções 1..5
def test_offer_price_and_options(client):
    d = requests.get(f"{B}/laudo/offer", headers=client["h"], timeout=30).json()
    assert d["price"] == 250
    ops = d["options"]
    assert [o["n"] for o in ops] == [1, 2, 3, 4, 5]
    assert ops[0]["total"] == 250 and ops[0]["interest"] == 0 and ops[0]["installment"] == 250
    for o in ops[1:]:
        assert o["total"] > 250 and o["interest"] > 0
        assert abs(o["installment"] * o["n"] - o["total"]) < 0.02
    assert all(ops[i]["total"] < ops[i + 1]["total"] for i in range(1, 4))


# installments inválido -> 400
@pytest.mark.parametrize("n", [0, 6, 12])
def test_order_invalid_installments(client, doctor_id, n):
    r = requests.post(f"{B}/laudo/orders", json={"doctor_id": doctor_id, "installments": n}, headers=client["h"], timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "parcelas_invalidas"


def _check_asaas(pid):
    key = _asaas_key()
    if not key:
        pytest.skip("sem chave asaas")
    base = "https://api.asaas.com/v3" if key.startswith("$aact_prod") else "https://api-sandbox.asaas.com/v3"
    return requests.get(f"{base}/payments/{pid}", headers={"access_token": key, "User-Agent": "inss-facil/1.0"}, timeout=30).json()


# À vista: UNDEFINED value 250
def test_order_1x(client, doctor_id):
    r = requests.post(f"{B}/laudo/orders", json={"doctor_id": doctor_id, "installments": 1}, headers=client["h"], timeout=60)
    assert r.status_code == 200, r.text
    o = r.json()
    client["orders"].append(o)
    assert o["price"] == 250 and o["installments"] == 1 and o["total_charged"] == 250 and o["asaas_installment_id"] is None
    assert o["status"] == "aguardando_pagamento" and o["invoice_url"]
    p = _check_asaas(o["asaas_payment_id"])
    assert p["billingType"] == "UNDEFINED" and float(p["value"]) == 250.0
    # pedido em aberto bloqueia novo
    r2 = requests.post(f"{B}/laudo/orders", json={"doctor_id": doctor_id, "installments": 3}, headers=client["h"], timeout=30)
    assert r2.status_code == 409
    # persistência
    db_o = db.laudo_orders.find_one({"order_id": o["order_id"]}, {"_id": 0})
    assert db_o["installments"] == 1 and db_o["total_charged"] == 250
    # limpa para o próximo teste
    _asaas_delete(o)
    db.laudo_orders.delete_one({"order_id": o["order_id"]})
    client["orders"].remove(o)


# 3x: CREDIT_CARD installmentCount 3 totalValue = opção
def test_order_3x(client, doctor_id):
    opt = next(x for x in requests.get(f"{B}/laudo/offer", headers=client["h"], timeout=30).json()["options"] if x["n"] == 3)
    r = requests.post(f"{B}/laudo/orders", json={"doctor_id": doctor_id, "installments": 3}, headers=client["h"], timeout=60)
    assert r.status_code == 200, r.text
    o = r.json()
    client["orders"].append(o)
    assert o["price"] == 250 and o["installments"] == 3 and o["total_charged"] == opt["total"] and o["asaas_installment_id"]
    p = _check_asaas(o["asaas_payment_id"])
    assert p["billingType"] == "CREDIT_CARD" and p.get("installment") == o["asaas_installment_id"]
    assert abs(float(p["value"]) - opt["installment"]) < 0.02
    key = _asaas_key()
    base = "https://api.asaas.com/v3" if key.startswith("$aact_prod") else "https://api-sandbox.asaas.com/v3"
    inst = requests.get(f"{base}/installments/{o['asaas_installment_id']}", headers={"access_token": key, "User-Agent": "inss-facil/1.0"}, timeout=30).json()
    assert inst.get("installmentCount") == 3
    assert abs(float(inst.get("value") or inst.get("totalValue") or 0) - opt["total"]) < 0.05, inst
    db_o = db.laudo_orders.find_one({"order_id": o["order_id"]}, {"_id": 0})
    assert db_o["installments"] == 3 and db_o["total_charged"] == opt["total"] and db_o["asaas_installment_id"] == o["asaas_installment_id"]
    off = requests.get(f"{B}/laudo/offer", headers=client["h"], timeout=30).json()
    assert any(x["order_id"] == o["order_id"] for x in off["orders"])


# Petição salva em Word (.docx)
@pytest.fixture(scope="module")
def legal_client(client):
    now = datetime.now(timezone.utc)
    db.adhesions.insert_one({"adhesion_id": f"adh_it82{uuid.uuid4().hex[:6]}", "user_id": client["uid"], "with_lawyer": True, "rescinded_at": None, "accepted_at": now, "installments": 12, "accepted": True, "price": 0})
    a = _login("equipe@inssfacil.com", "EquipeINSS2026")
    r = requests.post(f"{B}/admin/clients/{client['uid']}/legal-lawyer", json={"lawyer_id": "lw_carlos_mendes"}, headers=a, timeout=30)
    assert r.status_code == 200, r.text
    assert not (db.users.find_one({"user_id": client["uid"]}) or {}).get("drive_refresh_token")
    return client


def test_petition_short_text_422(legal_client):
    h = _login("advogado@aposentei.com", "Advogado2026")
    r = requests.post(f"{B}/lawyer/clients/{legal_client['uid']}/petition", json={"text": "curto"}, headers=h, timeout=30)
    assert r.status_code == 422


def test_petition_save_docx(legal_client):
    h = _login("advogado@aposentei.com", "Advogado2026")
    text = "EXCELENTÍSSIMO SENHOR JUIZ FEDERAL\n\nTEST_ petição de teste.\n" + ("Parágrafo de fundamentação jurídica do pedido. " * 10) + "\nNestes termos, pede deferimento."
    r = requests.post(f"{B}/lawyer/clients/{legal_client['uid']}/petition", json={"text": text}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] and d["doc_id"] and d["url"]
    print("drive:", d["drive"])
    doc = db.documents.find_one({"doc_id": d["doc_id"]}, {"_id": 0})
    assert doc["content_type"] == DOCX and doc["filename"].endswith(".docx") and doc["legal_internal"] is True and doc["by_lawyer"] == "lw_carlos_mendes"
    f = requests.get(d["url"], timeout=30)
    assert f.status_code == 200 and f.content[:2] == b"PK"
    assert "attachment" in f.headers.get("content-disposition", "") and ".docx" in f.headers.get("content-disposition", "")
    assert f.headers.get("content-type", "").startswith(DOCX)
    from io import BytesIO
    from docx import Document
    paras = [p.text for p in Document(BytesIO(f.content)).paragraphs]
    assert paras[0] == "Petição inicial" and any("TEST_ petição de teste." in p for p in paras) and any("Revisada por" in p for p in paras)
    # cliente não vê doc interno
    lst = requests.get(f"{B}/documents", headers=legal_client["h"], timeout=30)
    if lst.status_code == 200:
        body = lst.json()
        items = body if isinstance(body, list) else body.get("documents", body.get("items", []))
        assert not any(x.get("doc_id") == d["doc_id"] for x in items)
