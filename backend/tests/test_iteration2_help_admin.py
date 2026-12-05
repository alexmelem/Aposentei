import pytest
pytestmark = pytest.mark.skip(reason="superado: marketplace encerrado e regras de apoio jurídico mudaram")
# INSS Fácil iteration 2 regression: slots, help-requests, appointments, admin panel, config, profile, quiz, asaas/google not-configured
import os
import uuid
from datetime import datetime, date
import pytest
import requests
import holidays

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
T = 60


def _login(email, pwd):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pwd}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"login failed {email} {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="session")
def uh():
    return _login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="session")
def ah():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="session")
def created_appts():
    return []


@pytest.fixture(scope="session", autouse=True)
def cleanup(created_appts, ah):
    yield
    for a in created_appts:  # cancel to free slots (no delete endpoint)
        requests.post(f"{API}/admin/appointments/{a}/status", json={"status": "cancelado"}, headers=ah, timeout=T)
    requests.put(f"{API}/admin/config", json={"fee_self_pct": 15}, headers=ah, timeout=T)


@pytest.fixture(scope="session")
def test_user():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_User"}, timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"h": {"Authorization": f"Bearer {d['session_token']}"}, "user_id": d["user"]["user_id"]}


# ---- Slots
class TestSlots:
    def test_slots_business_days(self, uh):
        r = requests.get(f"{API}/slots", headers=uh, timeout=T)
        assert r.status_code == 200
        days = r.json()
        assert len(days) > 0
        br = holidays.Brazil(years=[2026, 2027])
        for d in days:
            dd = date.fromisoformat(d["date"])
            assert dd.weekday() < 5 and dd not in br
            for s in d["slots"]:
                st = datetime.fromisoformat(s["start"])
                assert s["start"].endswith("-03:00")
                assert 9 <= st.hour <= 17 and st.minute == 0
                assert s["label"] == f"{st.hour:02d}:00"


# ---- Help requests & appointments
class TestMeetings:
    def test_help_request_flow(self, uh, created_appts):
        days = requests.get(f"{API}/slots", headers=uh, timeout=T).json()
        slot = days[-1]["slots"][-1]["start"]
        r = requests.post(f"{API}/help-requests", json={"step": "TEST_govbr_1", "slot_start": slot, "note": "TEST_note"}, headers=uh, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        created_appts.append(d["appointment_id"])
        assert d["status"] == "aguardando_advogado" and d["source"] == "help" and d["lawyer_id"] is None
        r2 = requests.post(f"{API}/help-requests", json={"step": "TEST_dup", "slot_start": slot}, headers=uh, timeout=T)
        assert r2.status_code == 409 and r2.json()["detail"] == "horario_indisponivel"
        # slot gone from list
        flat = [s["start"] for dd in requests.get(f"{API}/slots", headers=uh, timeout=T).json() for s in dd["slots"]]
        assert slot not in flat

    def test_help_request_invalid_slot(self, uh):
        r = requests.post(f"{API}/help-requests", json={"step": "TEST_x", "slot_start": "2030-01-06T20:00:00-03:00"}, headers=uh, timeout=T)
        assert r.status_code == 409

    def test_help_request_saturday(self, uh):
        r = requests.post(f"{API}/help-requests", json={"step": "TEST_x", "slot_start": "2026-01-31T10:00:00-03:00"}, headers=uh, timeout=T)
        assert r.status_code == 409

    def test_appointment_with_lawyer(self, uh, created_appts):
        lws = requests.get(f"{API}/lawyers", headers=uh, timeout=T).json()
        days = requests.get(f"{API}/slots", headers=uh, timeout=T).json()
        slot = days[-1]["slots"][-1]["start"]
        r = requests.post(f"{API}/appointments", json={"lawyer_id": lws[0]["lawyer_id"], "scheduled_at": slot, "topic": "TEST_consulta"}, headers=uh, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        created_appts.append(d["appointment_id"])
        assert d["status"] == "confirmado" and d["lawyer_id"] == lws[0]["lawyer_id"]
        mine = [a["appointment_id"] for a in requests.get(f"{API}/appointments", headers=uh, timeout=T).json()]
        assert d["appointment_id"] in mine


# ---- Admin
class TestAdmin:
    def test_user_forbidden(self, uh):
        for p in ["/admin/requests", "/admin/clients", "/admin/google/status"]:
            assert requests.get(f"{API}{p}", headers=uh, timeout=T).status_code == 403
        assert requests.put(f"{API}/admin/config", json={"fee_self_pct": 20}, headers=uh, timeout=T).status_code == 403

    def test_admin_me_role(self, ah):
        assert requests.get(f"{API}/auth/me", headers=ah, timeout=T).json()["role"] == "admin"

    def test_requests_assign_status(self, uh, ah, created_appts):
        days = requests.get(f"{API}/slots", headers=uh, timeout=T).json()
        slot = days[-1]["slots"][0]["start"]
        r = requests.post(f"{API}/help-requests", json={"step": "TEST_assign", "slot_start": slot}, headers=uh, timeout=T)
        assert r.status_code == 200, r.text
        aid = r.json()["appointment_id"]
        created_appts.append(aid)
        rows = requests.get(f"{API}/admin/requests", headers=ah, timeout=T).json()
        row = next(x for x in rows if x["appointment_id"] == aid)
        assert row["client"]["email"] == "teste@inssfacil.com" and row["summary"]
        lw = requests.get(f"{API}/lawyers", headers=uh, timeout=T).json()[0]
        a = requests.post(f"{API}/admin/appointments/{aid}/assign", json={"lawyer_id": lw["lawyer_id"]}, headers=ah, timeout=T)
        assert a.status_code == 200
        rows = requests.get(f"{API}/admin/requests", headers=ah, timeout=T).json()
        row = next(x for x in rows if x["appointment_id"] == aid)
        assert row["status"] == "confirmado" and row["lawyer_id"] == lw["lawyer_id"]
        s = requests.post(f"{API}/admin/appointments/{aid}/status", json={"status": "concluido"}, headers=ah, timeout=T)
        assert s.status_code == 200 and s.json()["status"] == "concluido"
        assert requests.post(f"{API}/admin/appointments/{aid}/status", json={"status": "xx"}, headers=ah, timeout=T).status_code == 400
        assert requests.post(f"{API}/admin/appointments/apt_nope/assign", json={"lawyer_id": lw["lawyer_id"]}, headers=ah, timeout=T).status_code == 404

    def test_lawyer_crud(self, ah, uh):
        r = requests.post(f"{API}/admin/lawyers", json={"name": "TEST_Advogado", "email": "test_adv@example.com", "specialty": "Previdenciário", "oab": "SP 000000"}, headers=ah, timeout=T)
        assert r.status_code == 200, r.text
        lid = r.json()["lawyer_id"]
        u = requests.put(f"{API}/admin/lawyers/{lid}", json={"bio": "TEST_bio"}, headers=ah, timeout=T)
        assert u.status_code == 200 and u.json()["bio"] == "TEST_bio"
        assert requests.get(f"{API}/lawyers/{lid}", headers=uh, timeout=T).json()["bio"] == "TEST_bio"
        d = requests.delete(f"{API}/admin/lawyers/{lid}", headers=ah, timeout=T)
        assert d.status_code == 200
        assert requests.get(f"{API}/lawyers/{lid}", headers=uh, timeout=T).status_code == 404

    def test_clients_edit(self, ah, test_user):
        rows = requests.get(f"{API}/admin/clients", headers=ah, timeout=T).json()
        assert any(c.get("user_id") == test_user["user_id"] or c.get("user", {}).get("user_id") == test_user["user_id"] for c in rows)
        bad = requests.put(f"{API}/admin/clients/{test_user['user_id']}", json={"cpf": "123"}, headers=ah, timeout=T)
        assert bad.status_code == 400 and bad.json()["detail"] == "cpf_invalido"
        ok = requests.put(f"{API}/admin/clients/{test_user['user_id']}", json={"phone": "(11) 99999-0000"}, headers=ah, timeout=T)
        assert ok.status_code == 200 and ok.json()["phone"] == "11999990000"
        det = requests.get(f"{API}/admin/clients/{test_user['user_id']}", headers=ah, timeout=T)
        assert det.status_code == 200 and det.json()["user"]["phone"] == "11999990000"

    def test_approve_asaas(self, ah, test_user):
        uid = test_user["user_id"]
        r = requests.post(f"{API}/admin/clients/{uid}/approve", json={"retroativo_value": 10000}, headers=ah, timeout=T)
        # iteration 3: Asaas key is checked first -> 503 when not configured; otherwise cliente_sem_cpf
        assert (r.status_code == 503 and r.json()["detail"] == "asaas_not_configured") or (r.status_code == 400 and r.json()["detail"] == "cliente_sem_cpf")
        requests.put(f"{API}/admin/clients/{uid}", json={"cpf": "529.982.247-25"}, headers=ah, timeout=T)
        requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": True}, headers=test_user["h"], timeout=T)
        r = requests.post(f"{API}/admin/clients/{uid}/approve", json={"retroativo_value": 10000}, headers=ah, timeout=T)
        assert r.status_code == 503 and r.json()["detail"] == "asaas_not_configured"

    def test_google_not_configured(self, ah):
        s = requests.get(f"{API}/admin/google/status", headers=ah, timeout=T)
        assert s.status_code == 200
        print("google status:", s.json())
        c = requests.get(f"{API}/admin/google/connect-url", headers=ah, timeout=T)
        assert c.status_code == 503 and c.json()["detail"] == "google_not_configured"


# ---- Config & adhesion
class TestConfig:
    def test_config_validation_and_adhesion(self, ah, test_user):
        for bad in [0, 101, "abc"]:
            assert requests.put(f"{API}/admin/config", json={"fee_self_pct": bad}, headers=ah, timeout=T).status_code == 400
        r = requests.put(f"{API}/admin/config", json={"fee_self_pct": 20}, headers=ah, timeout=T)
        assert r.status_code == 200 and r.json()["fee_self_pct"] == 20
        assert requests.get(f"{API}/config", timeout=T).json()["fee_self_pct"] == 20
        a = requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": True}, headers=test_user["h"], timeout=T)
        assert a.status_code == 200 and a.json()["percentage"] == 20
        r = requests.put(f"{API}/admin/config", json={"fee_self_pct": 15}, headers=ah, timeout=T)
        assert r.json()["fee_self_pct"] == 15
        a = requests.post(f"{API}/adhesion", json={"with_lawyer": True, "accepted": True}, headers=test_user["h"], timeout=T)
        assert a.json()["percentage"] == 30 and a.json()["installments"] == 12


# ---- Profile
class TestProfile:
    def test_profile_cpf(self, test_user):
        h = test_user["h"]
        bad = requests.put(f"{API}/profile", json={"cpf": "1234"}, headers=h, timeout=T)
        assert bad.status_code == 400 and bad.json()["detail"] == "cpf_invalido"
        ok = requests.put(f"{API}/profile", json={"cpf": "111.444.777-35", "phone": "(21) 98888-7777"}, headers=h, timeout=T)
        assert ok.status_code == 200
        me = requests.get(f"{API}/auth/me", headers=h, timeout=T).json()
        assert me["cpf"] == "11144477735" and me["phone"] == "21988887777" and me["role"] == "user"

    def test_role_escalation_blocked(self, test_user):
        requests.put(f"{API}/profile", json={"role": "admin"}, headers=test_user["h"], timeout=T)
        assert requests.get(f"{API}/auth/me", headers=test_user["h"], timeout=T).json()["role"] == "user"


# ---- AI quiz
class TestQuiz:
    def test_quiz_until_result(self, test_user):
        h = test_user["h"]
        r = requests.post(f"{API}/ai/quiz/start", headers=h, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        qid = d["quiz_id"]
        print("Q0:", d["step"])
        step = d["step"]
        for i in range(16):
            if step.get("tipo") == "resultado":
                break
            ans = "pular_foto" if step.get("tipo") == "foto" else ("sim" if i % 2 == 0 else "nao")
            r = requests.post(f"{API}/ai/quiz/{qid}/answer", json={"answer": ans}, headers=h, timeout=120)
            assert r.status_code == 200, r.text
            step = r.json()["step"]
            print(f"Q{i+1}:", step.get("tipo"), step.get("texto") or step.get("benefit_name"))
        assert step.get("tipo") == "resultado"
        t = requests.get(f"{API}/triage/latest", headers=h, timeout=T)
        assert t.status_code == 200 and t.json() is not None, t.text
        print("triage:", t.json())
