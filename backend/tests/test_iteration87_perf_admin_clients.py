# Iter87: desempenho/consultas em lote — GET /api/admin/clients comparado com a lógica antiga (por cliente) direto no Mongo
import os, time, random
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient, DESCENDING

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PAID = {"RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"}


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def clients(admin_h):
    t0 = time.time()
    r = requests.get(f"{BASE_URL}/api/admin/clients", headers=admin_h)
    print(f"\n/admin/clients took {time.time() - t0:.2f}s, n={len(r.json()) if r.ok else '-'}")
    assert r.status_code == 200
    return r.json()


def test_timing(admin_h):
    ts = []
    for _ in range(3):
        t0 = time.time(); r = requests.get(f"{BASE_URL}/api/admin/clients", headers=admin_h); ts.append(time.time() - t0)
        assert r.status_code == 200
    print("timings", [round(x, 2) for x in ts])
    assert min(ts) < 5


def test_requires_admin():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"})
    if r.status_code != 200:
        pytest.skip("client login failed")
    r2 = requests.get(f"{BASE_URL}/api/admin/clients", headers={"Authorization": f"Bearer {r.json()['session_token']}"})
    assert r2.status_code in (401, 403)


def _expected(uid):
    t = DB.triages.find_one({"user_id": uid}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    adh = DB.adhesions.find_one({"user_id": uid}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    bill = DB.billings.find_one({"user_id": uid}, {"_id": 0})
    pays = (bill or {}).get("payments", [])
    return {
        "has_triage": bool(t), "ai_benefit": ((t or {}).get("ai_result") or {}).get("benefit_name"),
        "adhesion": {"plan": adh.get("plan"), "with_lawyer": bool(adh.get("with_lawyer"))} if adh else None,
        "billing_status": (bill or {}).get("status"), "documents": DB.documents.count_documents({"user_id": uid}),
        "paid": round(sum(float(p.get("value") or 0) for p in pays if p.get("status") in PAID), 2),
        "overdue": round(sum(float(p.get("value") or 0) for p in pays if p.get("status") == "OVERDUE"), 2),
        "rescinded": bool(adh and adh.get("rescinded_at")),
        "case_status": (DB.cases.find_one({"user_id": uid}, {"_id": 0, "status": 1}) or {}).get("status"),
    }


def test_fields_match_db(clients):
    assert isinstance(clients, list) and clients
    # prioriza clientes "ricos" (com adesão/cobrança/documentos) + alguns aleatórios
    rich = [c for c in clients if c.get("adhesion") or c.get("billing_status") or c.get("documents")]
    sample = rich[:4] + random.sample(clients, min(3, len(clients)))
    mismatches = []
    for c in sample:
        e = _expected(c["user_id"])
        for k in ["adhesion", "billing_status", "documents", "paid", "overdue", "rescinded", "case_status"]:
            if c.get(k) != e[k]:
                mismatches.append((c["email"], k, c.get(k), e[k]))
        if e["ai_benefit"] and c.get("benefit_name") != e["ai_benefit"]:
            mismatches.append((c["email"], "benefit_name", c.get("benefit_name"), e["ai_benefit"]))
        assert isinstance(c.get("docs_missing"), list)
        print("OK", c["email"], {k: c.get(k) for k in ["benefit_name", "adhesion", "billing_status", "documents", "paid", "overdue", "case_status", "docs_missing"]})
    assert not mismatches, mismatches


def test_all_clients_match_db(clients):
    # varre todos (base pequena no preview)
    bad = []
    for c in clients[:300]:
        e = _expected(c["user_id"])
        for k in ["adhesion", "billing_status", "documents", "paid", "overdue", "rescinded", "case_status"]:
            if c.get(k) != e[k]:
                bad.append((c["email"], k, c.get(k), e[k]))
    print("checked", min(len(clients), 300), "bad", len(bad))
    assert not bad, bad[:10]


def test_no_staff_in_list(clients):
    roles = {u["user_id"]: u.get("role") for u in DB.users.find({"user_id": {"$in": [c["user_id"] for c in clients]}}, {"_id": 0, "user_id": 1, "role": 1})}
    assert not [r for r in roles.values() if r in ("admin", "doctor", "lawyer")]
