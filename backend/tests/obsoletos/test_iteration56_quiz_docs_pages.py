# Iteration 56: real-AI quiz must request laudo (illness) / CNIS (contribution); path-choice maternidade; public pages content
import re
import uuid
import unicodedata

import pytest
import requests

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, _h

TAG = uuid.uuid4().hex[:6]
ILL = ("doen", "doente", "incapa", "acidente", "deficien", "saude", "tratamento", "remedio", "medic", "laudo", "dor", "afastad")
WORK = ("carteira", "contribu", "pagou", "inss", "trabalh", "carne", "vinculo", "emprego", "registrad")
RESULTS = {}


def _n(s):
    return unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()


@pytest.fixture(scope="module")
def client():
    em = f"test_it56_{TAG}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT56"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    yield d.get("token") or d.get("session_token"), uid
    for c in ("quizzes", "triages", "user_sessions"):
        DB[c].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})


def _run(tok, want_doc, words, avoid, skip_answer, max_answers=8):
    r = requests.post(f"{BASE}/api/ai/quiz/start", headers=_h(tok), timeout=180)
    assert r.status_code == 200, r.text
    d = r.json()
    qid, step = d["quiz_id"], d["step"]
    log = []
    for i in range(max_answers + 1):
        t = _n(step.get("texto"))
        log.append((step.get("tipo"), step.get("documento"), step.get("texto")))
        if step.get("tipo") == "foto":
            doc = _n(step.get("documento"))
            if doc == want_doc or any(w in t for w in ((want_doc,) + (("atestado",) if want_doc == "laudo" else ()))):
                r = requests.post(f"{BASE}/api/ai/quiz/{qid}/answer", json={"answer": skip_answer}, headers=_h(tok), timeout=180)
                assert r.status_code == 200, r.text
                nxt = r.json()["step"]
                print("after", skip_answer, "->", nxt.get("tipo"), nxt.get("documento"), nxt.get("texto") or nxt.get("benefit_name"))
                assert nxt.get("tipo") in ("pergunta", "foto", "resultado")
                return i, log
            ans = "pular_foto"
        elif step.get("tipo") == "resultado":
            return None, log
        else:
            if any(w in t for w in avoid):
                ans = "nao"
            elif any(w in t for w in words):
                ans = "sim"
            else:
                ans = "nao"
        if i == max_answers:
            break
        r = requests.post(f"{BASE}/api/ai/quiz/{qid}/answer", json={"answer": ans}, headers=_h(tok), timeout=180)
        assert r.status_code == 200, r.text
        step = r.json()["step"]
        log[-1] = log[-1] + (ans,)
    return None, log


# Scenario A: illness answers -> AI asks photo of laudo
class TestQuizLaudo:
    def test_illness_requests_laudo(self, client):
        tok, _ = client
        n, log = _run(tok, "laudo", ILL, (), "sem_laudo")
        for row in log:
            print("A:", row)
        print("A answers until laudo:", n)
        assert n is not None and n <= 6, f"laudo not requested in 6 answers: {log}"


# Scenario B: worked with carteira -> AI asks CNIS
class TestQuizCnis:
    def test_work_requests_cnis(self, client):
        tok, _ = client
        n, log = _run(tok, "cnis", WORK, ILL, "sem_cnis")
        for row in log:
            print("B:", row)
        print("B answers until CNIS:", n)
        assert n is not None and n <= 6, f"CNIS not requested in 6 answers: {log}"


# path-choice maternidade accepted and persisted
class TestPathChoice:
    def test_maternidade(self, client):
        tok, uid = client
        r = requests.post(f"{BASE}/api/path-choice", json={"path": "maternidade"}, headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json() == {"ok": True, "path": "maternidade"}
        assert DB.users.find_one({"user_id": uid})["path_choice"] == "maternidade"

    def test_invalid(self, client):
        tok, _ = client
        r = requests.post(f"{BASE}/api/path-choice", json={"path": "xpto"}, headers=_h(tok), timeout=30)
        assert r.status_code == 400


def _get(path):
    r = requests.get(f"{BASE}{path}", timeout=30)
    assert r.status_code == 200, (path, r.status_code)
    assert "text/html" in r.headers.get("content-type", "")
    h = r.text
    assert h.lstrip().lower().startswith("<!doctype html") or "<html" in h[:300].lower()
    assert "</html>" in h.lower()
    return h


# Public pages content + links
class TestPages:
    def test_termos(self):
        h = _get("/api/termos")
        assert "6-A. Consulta médica com médico parceiro" in h
        assert "Esqueci minha senha" in h
        assert "depois que o INSS conceder o benefício e você começar a receber" in h

    def test_privacidade(self):
        h = _get("/api/privacidade")
        assert "Médicos parceiros" in h and "Autentique" in h

    def test_conheca(self):
        h = _get("/api/conheca")
        assert "{{" not in h, re.findall(r"\{\{\w+\}\}", h)
        assert "Junta de Recursos" in h
        assert "Justiça Federal" in h
        assert "laudo" in h.lower() and "CNIS" in h

    def test_excluir_conta(self):
        _get("/api/excluir-conta")

    def test_internal_links(self):
        bad = []
        for p in ("/api/termos", "/api/privacidade", "/api/conheca", "/api/excluir-conta"):
            h = _get(p)
            for href in set(re.findall(r"href=['\"]([^'\"]+)['\"]", h)):
                if "/api/" in href and href.startswith("http"):
                    rr = requests.get(href, timeout=30)
                    if rr.status_code != 200:
                        bad.append((p, href, rr.status_code))
                elif href.startswith("/api/"):
                    rr = requests.get(BASE + href, timeout=30)
                    if rr.status_code != 200:
                        bad.append((p, href, rr.status_code))
        assert not bad, bad
