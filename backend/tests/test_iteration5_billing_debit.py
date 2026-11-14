# Iteration 5: concessão (granted notif), retroativo/mensalidades billing (demo), slip HTML, PIX, débito automático PrevSempre, adesão com autorização de desconto
import os
import uuid
from datetime import date
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}


def _login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _signup(tag):
    email = f"test_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag}"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    return d["session_token"], d["user"]["user_id"]


@pytest.fixture(scope="module")
def admin_h():
    return _h(_login(**ADMIN)["session_token"])


@pytest.fixture(scope="module")
def client_a():
    tok, uid = _signup("bill")
    return _h(tok), uid


@pytest.fixture(scope="module")
def client_noadh():
    tok, uid = _signup("noadh")
    return _h(tok), uid


# Adhesion requires authorize_discount
class TestAdhesion:
    def test_without_authorize(self, client_a):
        r = requests.post(f"{API}/adhesion", headers=client_a[0], json={"with_lawyer": True, "accepted": True}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "must_authorize_discount"

    def test_with_authorize(self, client_a):
        r = requests.post(f"{API}/adhesion", headers=client_a[0], json={"with_lawyer": True, "accepted": True, "authorize_discount": True}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["percentage"] == 30


# Case update -> granted notification
class TestGranted:
    def test_deferido_notification(self, admin_h, client_a):
        r = requests.post(f"{API}/admin/clients/{client_a[1]}/case-update", headers=admin_h, json={"status": "deferido", "text": ""}, timeout=30)
        assert r.status_code == 200, r.text
        n = requests.get(f"{API}/notifications", headers=client_a[0], timeout=30).json()
        g = [x for x in n if x.get("kind") == "granted"]
        assert g and g[0]["title"] == "🎉 Benefício aprovado!", n


# Retroativo + mensalidades billing (demo)
class TestBilling:
    def test_retro_non_admin_403(self, client_a):
        r = requests.post(f"{API}/admin/clients/{client_a[1]}/retroativo", headers=client_a[0], json={"retroativo_value": 10000}, timeout=30)
        assert r.status_code == 403

    def test_retro_no_adhesion_400(self, admin_h, client_noadh):
        r = requests.post(f"{API}/admin/clients/{client_noadh[1]}/retroativo", headers=admin_h, json={"retroativo_value": 10000}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "cliente_sem_adesao"

    def test_retro_ok_then_409(self, admin_h, client_a):
        r = requests.post(f"{API}/admin/clients/{client_a[1]}/retroativo", headers=admin_h, json={"retroativo_value": 10000}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["mode"] == "demo"
        p = [x for x in d["payments"] if x["kind"] == "retroativo"]
        assert len(p) == 1 and p[0]["value"] == 3000
        assert p[0]["digitable_line"] and p[0]["bank_slip_url"].startswith("https://")
        r2 = requests.post(f"{API}/admin/clients/{client_a[1]}/retroativo", headers=admin_h, json={"retroativo_value": 10000}, timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"] == "retroativo_ja_cobrado"

    def test_retro_invalid_value(self, admin_h, client_a):
        r = requests.post(f"{API}/admin/clients/{client_a[1]}/retroativo", headers=admin_h, json={"retroativo_value": 0}, timeout=30)
        assert r.status_code == 422

    def test_monthly_ok_then_409(self, admin_h, client_a):
        r = requests.post(f"{API}/admin/clients/{client_a[1]}/mensalidades", headers=admin_h, json={"monthly_value": 1500}, timeout=60)
        assert r.status_code == 200, r.text
        m = [x for x in r.json()["payments"] if x["kind"] == "mensal"]
        assert len(m) == 12 and all(x["value"] == 450 for x in m)
        assert [x["installment_number"] for x in m] == list(range(1, 13))
        t = date.today()
        for i, x in enumerate(m):
            y, mo = t.year + (t.month - 1 + i + 1) // 12, (t.month - 1 + i + 1) % 12 + 1
            assert x["due_date"] == f"{y:04d}-{mo:02d}-10", x["due_date"]
        r2 = requests.post(f"{API}/admin/clients/{client_a[1]}/mensalidades", headers=admin_h, json={"monthly_value": 1500}, timeout=30)
        assert r2.status_code == 409

    def test_client_billing_and_pix_and_slip(self, client_a):
        b = requests.get(f"{API}/billing", headers=client_a[0], timeout=30).json()
        assert len(b["payments"]) == 13 and "asaas_customer_id" not in b and "monthly_lock" not in b
        p = b["payments"][0]
        pix = requests.get(f"{API}/billing/{p['asaas_payment_id']}/pix", headers=client_a[0], timeout=30)
        assert pix.status_code == 200 and "DEMONSTRACAO" in pix.json()["payload"]
        s = requests.get(p["bank_slip_url"], timeout=30)
        assert s.status_code == 200 and "text/html" in s.headers["content-type"] and "BOLETO DE DEMONSTRAÇÃO" in s.text
        bad = requests.get(f"{API}/billing/slip/{p['asaas_payment_id']}?s=wrong", timeout=30)
        assert bad.status_code == 404

    def test_pix_other_user_404(self, client_a, client_noadh):
        b = requests.get(f"{API}/billing", headers=client_a[0], timeout=30).json()
        r = requests.get(f"{API}/billing/{b['payments'][0]['asaas_payment_id']}/pix", headers=client_noadh[0], timeout=30)
        assert r.status_code == 404

    def test_billing_notifications(self, client_a):
        n = requests.get(f"{API}/notifications", headers=client_a[0], timeout=30).json()
        assert len([x for x in n if x.get("kind") == "billing"]) >= 2


# Debit authorization (PrevSempre / boleto)
BASE_DEBIT = {"method": "prevsempre", "uf": "SP", "own_account": True, "legal_rep": False, "subsistence_ok": True, "authorize": True}


class TestDebit:
    @pytest.mark.parametrize("patch,detail", [
        ({"uf": "AC"}, "estado_nao_atendido"), ({"uf": "ro"}, "estado_nao_atendido"),
        ({"legal_rep": True}, "representante_legal_nao_atendido"),
        ({"own_account": False}, "conta_deve_ser_do_titular"),
        ({"subsistence_ok": False}, "precisa_autorizar"), ({"authorize": False}, "precisa_autorizar"),
        ({"method": "pix"}, "metodo_invalido"),
    ])
    def test_invalid(self, client_noadh, patch, detail):
        r = requests.post(f"{API}/debit-authorization", headers=client_noadh[0], json={**BASE_DEBIT, **patch}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == detail

    def test_boleto_in_ac_allowed(self, client_noadh):
        r = requests.post(f"{API}/debit-authorization", headers=client_noadh[0], json={**BASE_DEBIT, "method": "boleto", "uf": "AC", "bank_name": "Caixa", "agency": "1234", "account": "5678-9"}, timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "boleto"

    def test_prevsempre_ok_and_get(self, client_a):
        r = requests.post(f"{API}/debit-authorization", headers=client_a[0], json=BASE_DEBIT, timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "pendente" and r.json()["bank_name"] == "Banco Mercantil"
        g = requests.get(f"{API}/debit-authorization", headers=client_a[0], timeout=30).json()
        assert g["status"] == "pendente" and g["status_label"] == "Aguardando abrir a conta no Banco Mercantil"

    def test_admin_set_status(self, admin_h, client_a):
        bad = requests.put(f"{API}/admin/clients/{client_a[1]}/debit-authorization", headers=admin_h, json={"status": "xx"}, timeout=30)
        assert bad.status_code == 400
        r = requests.put(f"{API}/admin/clients/{client_a[1]}/debit-authorization", headers=admin_h, json={"status": "ativo"}, timeout=30)
        assert r.status_code == 200 and r.json()["status_label"] == "Desconto automático ativo"
        g = requests.get(f"{API}/debit-authorization", headers=client_a[0], timeout=30).json()
        assert g["status"] == "ativo"
        n = requests.get(f"{API}/notifications", headers=client_a[0], timeout=30).json()
        assert any(x["title"] == "Pagamento dos honorários" for x in n)

    def test_admin_set_status_non_admin_403(self, client_a):
        r = requests.put(f"{API}/admin/clients/{client_a[1]}/debit-authorization", headers=client_a[0], json={"status": "ativo"}, timeout=30)
        assert r.status_code == 403

    def test_admin_status_no_record_404(self, admin_h):
        tok, uid = _signup("nodebit")
        r = requests.put(f"{API}/admin/clients/{uid}/debit-authorization", headers=admin_h, json={"status": "ativo"}, timeout=30)
        assert r.status_code == 404

    def test_admin_client_detail(self, admin_h, client_a):
        d = requests.get(f"{API}/admin/clients/{client_a[1]}", headers=admin_h, timeout=30).json()
        assert d["debit"]["status"] == "ativo" and "pendente" in d["debit_statuses"]
        assert len(d["billing"]["payments"]) == 13
