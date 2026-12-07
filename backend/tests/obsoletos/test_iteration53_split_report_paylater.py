# Iteration 53: Relatório de repasses (GET /api/admin/finance/split-report) + PLAN_REMINDERS "só paga depois de receber do INSS"
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, ADMIN, BRT, _h, _login

sys.path.insert(0, "/app/backend")
TAG = uuid.uuid4().hex[:6]
NOW = datetime.now(timezone.utc)
ORDERS, PAYOUTS, BILLS, PPP, CNIS, USERS = [], [], [], [], [], []


def _month(t):
    return t.astimezone(BRT).strftime("%Y-%m")


def _report(tok, months=12):
    r = requests.get(f"{BASE}/api/admin/finance/split-report", params={"months": months}, headers=_h(tok), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _row(rep, k):
    return next((m for m in rep["months"] if m["month"] == k), {"revenue": 0, "doctors": 0, "lawyers": 0, "app": 0})


def _order(status, price, paid_at, fee=0.0, doctor_paid_at=None):
    oid = f"TEST_lo_{TAG}_{len(ORDERS)}"
    doc = {"order_id": oid, "user_id": "TEST_user", "status": status, "price": price, "doctor_fee": fee, "paid_at": paid_at, "created_at": NOW}
    if doctor_paid_at:
        doc["doctor_paid_at"] = doctor_paid_at
    DB.laudo_orders.insert_one(doc)
    ORDERS.append(oid)


def _payout(status, value, paid_at=None):
    pid = f"TEST_lp_{TAG}_{len(PAYOUTS)}"
    doc = {"payout_id": pid, "lawyer_id": "TEST_law", "status": status, "value": value, "label": "TEST_", "kind": "TEST_manual", "ref": pid, "created_at": NOW}
    if paid_at:
        doc["paid_at"] = paid_at
    DB.lawyer_payouts.insert_one(doc)
    PAYOUTS.append(pid)


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def seeded(admin_tok):
    before = _report(admin_tok)
    try:
        yield from _seed(admin_tok, before)
    finally:
        _cleanup()


def _seed(admin_tok, before):
    # current-month data
    _order("pago", 300.0, NOW)                                   # +300 revenue
    _order("medico_pago", 300.0, NOW, fee=200.0, doctor_paid_at=NOW)  # +300 revenue, +200 doctors
    _order("reembolsado", 300.0, NOW)                            # excluded
    _order("reembolsando", 300.0, NOW)                           # excluded
    _order("laudo_enviado", 250.0, NOW, fee=150.0)               # +250 revenue, +150 pending doctors
    _payout("pago", 100.0, NOW)                                  # +100 lawyers
    _payout("a_pagar", 80.0)                                     # +80 pending lawyers
    _payout("verificar", 20.0)                                   # +20 pending lawyers
    _payout("pagando", 999.0)                                    # ignored
    uid = f"TEST_bill_{TAG}"
    DB.billings.insert_one({"user_id": uid, "TEST": True, "payments": [
        {"asaas_payment_id": f"TEST_p1_{TAG}", "value": 50.0, "status": "RECEIVED", "paid_at": NOW},
        {"asaas_payment_id": f"TEST_p2_{TAG}", "value": 25.0, "status": "RECEIVED_IN_CASH", "paid_at": NOW},
        {"asaas_payment_id": f"TEST_p3_{TAG}", "value": 999.0, "status": "PENDING", "paid_at": NOW},
        {"asaas_payment_id": f"TEST_p4_{TAG}", "value": 888.0, "status": "REFUNDED", "paid_at": NOW},
    ]})
    BILLS.append(uid)
    DB.ppp_analyses.insert_one({"ppp_id": f"TEST_ppp_{TAG}", "user_id": "TEST_user", "status": "pago", "value": 40.0, "paid_at": NOW})
    PPP.append(f"TEST_ppp_{TAG}")
    DB.cnis_support.insert_one({"asaas_payment_id": f"TEST_cnis_{TAG}", "user_id": "TEST_user", "status": "pago", "value": 30.0, "paid_at": NOW})
    CNIS.append(f"TEST_cnis_{TAG}")
    # timezone boundary: 1st day of a month 3 months ago at 02:00 UTC = 23:00 BRT of previous month
    m = NOW.astimezone(BRT).replace(day=1)
    for _ in range(3):
        m = (m - timedelta(days=1)).replace(day=1)
    boundary = datetime(m.year, m.month, 1, 2, 0, tzinfo=timezone.utc)
    _payout("pago", 7.0, boundary)
    # too old (> 12 months)
    _order("pago", 111.0, NOW - timedelta(days=500))
    # 13th month back (outside a 12-month window incl. current month), 15th day noon BRT
    t = NOW.astimezone(BRT).replace(day=15, hour=12)
    t = t.replace(year=t.year - 1)
    _order("pago", 13.0, t.astimezone(timezone.utc))
    after = _report(admin_tok)
    yield before, after, boundary


def _cleanup():
    DB.laudo_orders.delete_many({"order_id": {"$in": ORDERS}})
    DB.lawyer_payouts.delete_many({"payout_id": {"$in": PAYOUTS}})
    DB.billings.delete_many({"user_id": {"$in": BILLS}})
    DB.ppp_analyses.delete_many({"ppp_id": {"$in": PPP}})
    DB.cnis_support.delete_many({"asaas_payment_id": {"$in": CNIS}})
    for u in USERS:
        DB.users.delete_one({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})


class TestSplitReportAuth:
    def test_requires_auth(self):
        r = requests.get(f"{BASE}/api/admin/finance/split-report", timeout=30)
        assert r.status_code in (401, 403)

    def test_client_forbidden(self):
        em = f"test_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_Split Cliente"}, timeout=30)
        assert r.status_code == 200, r.text
        USERS.append(r.json()["user"]["user_id"])
        r2 = requests.get(f"{BASE}/api/admin/finance/split-report", headers=_h(r.json()["session_token"]), timeout=30)
        assert r2.status_code == 403

    def test_shape(self, admin_tok):
        rep = _report(admin_tok)
        assert set(rep) >= {"months", "totals", "pending"}
        assert set(rep["totals"]) == {"revenue", "doctors", "lawyers", "app"}
        assert set(rep["pending"]) == {"doctors", "lawyers"}
        for m in rep["months"]:
            assert len(m["month"]) == 7 and m["month"][4] == "-"
            assert abs(m["app"] - (m["revenue"] - m["doctors"] - m["lawyers"])) < 0.01
        ks = [m["month"] for m in rep["months"]]
        assert ks == sorted(ks, reverse=True)

    def test_months_param_clamped(self, admin_tok):
        for v in (0, -5, 100):
            r = requests.get(f"{BASE}/api/admin/finance/split-report", params={"months": v}, headers=_h(admin_tok), timeout=30)
            assert r.status_code == 200, (v, r.text)


class TestSplitReportSums:
    def test_current_month_deltas(self, seeded):
        before, after, _ = seeded
        k = _month(NOW)
        b, a = _row(before, k), _row(after, k)
        assert round(a["revenue"] - b["revenue"], 2) == 995.0  # 300+300+250+50+25+40+30

    def test_current_month_doctors_lawyers_app(self, seeded):
        before, after, _ = seeded
        k = _month(NOW)
        b, a = _row(before, k), _row(after, k)
        assert round(a["doctors"] - b["doctors"], 2) == 200.0
        assert round(a["lawyers"] - b["lawyers"], 2) == 100.0
        assert round(a["app"] - b["app"], 2) == round(995.0 - 200.0 - 100.0, 2)

    def test_totals_deltas(self, seeded):
        before, after, _ = seeded
        t0, t1 = before["totals"], after["totals"]
        assert round(t1["revenue"] - t0["revenue"], 2) == 995.0
        assert round(t1["doctors"] - t0["doctors"], 2) == 200.0
        assert round(t1["lawyers"] - t0["lawyers"], 2) == 107.0
        assert round(t1["app"] - t0["app"], 2) == round(995.0 - 200.0 - 107.0, 2)
        assert abs(t1["revenue"] - sum(m["revenue"] for m in after["months"])) < 0.01

    def test_pending_deltas(self, seeded):
        before, after, _ = seeded
        assert round(after["pending"]["doctors"] - before["pending"]["doctors"], 2) == 150.0
        assert round(after["pending"]["lawyers"] - before["pending"]["lawyers"], 2) == 100.0

    def test_brasilia_month_boundary(self, seeded):
        before, after, boundary = seeded
        brt_k = _month(boundary)
        utc_k = boundary.strftime("%Y-%m")
        assert brt_k != utc_k
        assert round(_row(after, brt_k)["lawyers"] - _row(before, brt_k)["lawyers"], 2) == 7.0
        assert round(_row(after, utc_k)["lawyers"] - _row(before, utc_k)["lawyers"], 2) == 0.0

    def test_window_12_months_count(self, seeded):
        _, after, _ = seeded
        now_k = _month(NOW)
        y, m = int(now_k[:4]), int(now_k[5:])
        m0 = m - 11
        y0 = y + (m0 - 1) // 12
        m0 = (m0 - 1) % 12 + 1
        oldest_allowed = f"{y0:04d}-{m0:02d}"
        assert all(r["month"] >= oldest_allowed for r in after["months"]), [r["month"] for r in after["months"]]


class TestPlanReminders:
    def test_reminders_mention_pay_after_inss(self):
        import importlib
        srv = importlib.import_module("server")
        assert len(srv.PLAN_REMINDERS) == 3
        for title, body in srv.PLAN_REMINDERS:
            low = body.lower()
            assert "só paga depois" in low, body
            assert ("receb" in low) and ("inss" in low or "concedido" in low), body
