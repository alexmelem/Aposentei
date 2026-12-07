# Iteration 20 retest: triage history eligibility flag + quiz-based triage-analysis + admin endpoints
import os, json, requests, pytest
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
S = json.load(open("/tmp/iter20_user.json"))
H = {"Authorization": f"Bearer {S['token']}"}


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# Triage history: non-eligible -> positive False, benefit_name from ai_result
def test_history_non_eligible():
    rows = requests.get(f"{API}/triage/history", headers=H).json()
    assert len(rows) == 2
    new = rows[0]
    assert new["triage_id"] == S["new"]
    assert new["positive"] is False
    assert new["benefit_name"] == "Aposentadoria por Idade"
    assert "ai_result" not in new and "_id" not in new


def test_history_eligible_old():
    rows = requests.get(f"{API}/triage/history", headers=H).json()
    old = rows[1]
    assert old["triage_id"] == S["old"]
    assert old["positive"] is True
    assert old["benefit_name"] == "Auxílio-Doença"


# triage-analysis for quiz triage must use qa answers
def test_triage_analysis_uses_quiz_answers():
    r = requests.post(f"{API}/ai/triage-analysis", headers=H, stream=True, timeout=120)
    assert r.status_code == 200
    text = "".join(line for line in r.iter_lines(decode_unicode=True) if line)
    print(text[:800])
    low = text.lower()
    assert "não recebi" not in low and "nao recebi" not in low
    assert len(text) > 50


def test_history_requires_auth():
    assert requests.get(f"{API}/triage/history").status_code == 401


# Admin tabs data
@pytest.mark.parametrize("path", ["/admin/requests", "/admin/clients", "/admin/lawyers", "/admin/finance"])
def test_admin_lists(admin_h, path):
    r = requests.get(f"{API}{path}", headers=admin_h)
    assert r.status_code == 200, r.text[:200]
