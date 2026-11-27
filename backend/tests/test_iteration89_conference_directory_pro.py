# Iter89: conferência CNIS/PPP (requisitos, IN 128, PDF, checklist), diretório de profissionais, mural, preço do profissional, planos encerrados
import asyncio
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
PNG = bytes.fromhex("89504E470D0A1A0A0000000D49484452000000010000000108060000001F15C4890000000D49444154789C6360000002000154A24F5D0000000049454E44AE426082")


def _db():
    return AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def run(coro_fn):
    async def w():
        return await coro_fn(_db())
    return asyncio.new_event_loop().run_until_complete(w())


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def client_h():
    return login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="module")
def admin_h():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def lawyer_h():
    return login("advogado@aposentei.com", "Advogado2026")


@pytest.fixture(scope="module")
def doctor_h():
    return login("medico@aposentei.com", "Medico2026")


@pytest.fixture(scope="module")
def test_user():
    """TEST_ client: cria via signup, injeta triagem com carteira assinada (exige CNIS); hard-delete no final."""
    email = f"test_iter89_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TEST_pass89", "name": "TEST_ Cliente Iter89", "phone": "11987654321", "accept_terms": True})
    assert r.status_code in (200, 201), r.text
    tok = r.json()["session_token"]
    uid = r.json()["user"]["user_id"]
    tri = f"tri_test89_{uuid.uuid4().hex[:6]}"

    async def setup(db):
        await db.users.update_one({"user_id": uid}, {"$set": {"cpf": "52998224725"}})
        await db.triages.insert_one({"triage_id": tri, "user_id": uid, "answers": {"trabalhou_com_carteira": True, "idade": 63, "anos_contribuicao": 14},
                                     "recommended_benefit": "aposentadoria_idade", "ai_result": {"benefit_name": "Aposentadoria por idade", "elegivel": True, "explicacao": "TEST_"},
                                     "created_at": datetime.now(timezone.utc)})
    run(setup)
    h = {"Authorization": f"Bearer {tok}"}
    yield {"h": h, "uid": uid, "triage_id": tri}
    requests.post(f"{API}/account/hard-delete", headers=h, json={"confirm": True})

    async def clean(db):  # só o que este teste criou
        await db.triages.delete_many({"user_id": uid})
        await db.documents.delete_many({"user_id": uid})
        await db.conferences.delete_many({"user_id": uid})
        await db.mural_posts.delete_many({"user_id": uid})
        await db.credit_ledger.delete_many({"user_id": uid})
    run(clean)


# ---------- Conferência: requisitos / IN 128 / PDF
class TestConference:
    def test_requirements_client(self, client_h):
        r = requests.get(f"{API}/conference/requirements", headers=client_h)
        assert r.status_code == 200
        d = r.json()
        for k in ("need_cnis", "need_ppp", "missing", "in128", "has_cnis", "has_ppp"):
            assert k in d
        assert d["need_cnis"] is True and "cnis" in d["missing"]
        assert d["in128"]["atualizada_em"] and d["in128"]["ultima_norma"]

    def test_admin_in128_check(self, admin_h, client_h):
        assert requests.post(f"{API}/admin/in128/check", headers=client_h).status_code in (401, 403)
        r = requests.post(f"{API}/admin/in128/check", headers=admin_h, timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        print("in128:", d)
        assert d["status"] in ("indisponivel", "ok")
        assert d["atualizada_em"] == "12/08/2026" or d["status"] == "ok"
        assert "IN" in d["ultima_norma"] or "Instrução" in d["ultima_norma"]

    def test_pdf_header_and_token(self, client_h):
        r = requests.get(f"{API}/conference/cf_testpdf01/pdf", headers=client_h)
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
        tok = client_h["Authorization"].split(" ")[1]
        r2 = requests.get(f"{API}/conference/cf_testpdf01/pdf?token={tok}")
        assert r2.status_code == 200 and r2.content[:4] == b"%PDF"
        assert requests.get(f"{API}/conference/cf_testpdf01/pdf").status_code == 401
        assert requests.get(f"{API}/conference/cf_nao_existe/pdf", headers=client_h).status_code == 404

    def test_conference_flow_test_user(self, test_user):
        h, uid = test_user["h"], test_user["uid"]
        req = requests.get(f"{API}/conference/requirements", headers=h).json()
        assert req["need_cnis"] is True and req["missing"] == ["cnis"]
        assert requests.post(f"{API}/conference", headers=h).json()["detail"] == "sem_cnis_ppp"

        async def add_ppp(db):
            await db.documents.insert_one({"doc_id": f"doc_test89p_{uuid.uuid4().hex[:6]}", "user_id": uid, "kind": "ppp", "filename": "TEST_ppp.pdf", "deleted_at": None,
                                           "analysis": "PPP empresa X 2001-2005 ruído 80 dB", "created_at": datetime.now(timezone.utc)})
        run(add_ppp)
        r = requests.post(f"{API}/conference", headers=h)
        assert r.status_code == 400 and r.json()["detail"] == "falta_cnis", r.text

        async def add_cnis(db):
            await db.documents.insert_one({"doc_id": f"doc_test89c_{uuid.uuid4().hex[:6]}", "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                                           "analysis": "CNIS: Vínculo 1 Empresa ABC 01/03/1995 a sem data de saída, indicador PEXT; Vínculo 2 Loja Y 02/2006-12/2015 remunerações completas; "
                                                       "Contribuinte individual 01/2016-06/2016 indicador PREC-MENOR-MIN. Total 14 anos e 2 meses.", "created_at": datetime.now(timezone.utc)})
        run(add_cnis)
        r = requests.post(f"{API}/conference", headers=h, timeout=90)
        assert r.status_code == 402 and r.json()["detail"] == "sem_creditos", r.text

        run(lambda db: db.users.update_one({"user_id": uid}, {"$set": {"ai_credits": 1}}))
        r = requests.post(f"{API}/conference", headers=h, timeout=240)
        gateway_timeout = r.status_code in (502, 504)  # LLM > ~60s: ingress corta, mas o backend termina e grava
        if gateway_timeout:
            import time
            c = None
            for _ in range(24):
                time.sleep(5)
                confs = requests.get(f"{API}/credits", headers=h).json()["conferences"]
                if confs:
                    c = confs[0]
                    break
            assert c, "conferência não foi gravada após o 502"
        else:
            assert r.status_code == 200, r.text
            c = r.json()
        res = c["result"]
        print("benef:", res.get("beneficio"), "itens:", len(res["itens"]), "reanalise:", bool(res.get("reanalise")), "in128:", res.get("in128"))
        assert res["itens"] and res.get("conclusao")
        assert res["in128"]["atualizada_em"] and res["in128"]["fonte"].startswith("https://portalin")
        assert isinstance(res.get("reanalise"), dict) and res["reanalise"].get("explicacao")
        nc = [(i, it) for i, it in enumerate(res["itens"]) if it.get("documentos")]
        assert nc, "nenhum item Não Cumprido com documentos"
        u = requests.get(f"{API}/credits", headers=h).json()
        assert u["balance"] == 0
        t = run(lambda db: db.triages.find_one({"triage_id": test_user["triage_id"]}, {"_id": 0}))
        assert t["ai_result"]["revised_by_docs"] is True and t["ai_result"]["revised_conf_id"] == c["conf_id"]

        # checklist: upload + marca tarefa
        up = requests.post(f"{API}/upload", headers=h, files={"file": ("TEST_ctps.png", PNG, "image/png")}, data={"kind": "ctps"})
        assert up.status_code == 200, up.text
        doc_id = up.json()["doc_id"]
        i, _ = nc[0]
        assert requests.post(f"{API}/conference/{c['conf_id']}/docs", headers=h, json={"item": i, "doc": 0, "doc_id": "doc_nao"}).status_code == 404
        assert requests.post(f"{API}/conference/{c['conf_id']}/docs", headers=h, json={"item": 59, "doc": 0, "doc_id": doc_id}).status_code == 404
        r = requests.post(f"{API}/conference/{c['conf_id']}/docs", headers=h, json={"item": i, "doc": 0, "doc_id": doc_id})
        assert r.status_code == 200, r.text
        task = r.json()["result"]["itens"][i]["documentos"][0]
        assert task["done"] is True and task["doc_id"] == doc_id
        pdf = requests.get(f"{API}/conference/{c['conf_id']}/pdf", headers=h)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        assert not gateway_timeout, "POST /api/conference levou mais que o timeout do ingress (~60s): cliente recebe 502 mas o crédito foi consumido"


# ---------- Diretório + mural
class TestDirectoryMural:
    def test_directory(self, client_h):
        r = requests.get(f"{API}/directory", headers=client_h)
        assert r.status_code == 200
        d = r.json()
        assert d["min_price"] == {"lawyer": 150.0, "doctor": 250.0}
        assert "system_phone" in d and isinstance(d["posts"], list)
        assert any(l["id"] == "lw_carlos_mendes" for l in d["lawyers"]), d["lawyers"]
        assert d["doctors"] and all(x["price"] >= 250 for x in d["doctors"]) and all(x["price"] >= 150 for x in d["lawyers"])

    def test_mural_validation_and_lawyer_accept(self, test_user, lawyer_h, doctor_h):
        h, uid = test_user["h"], test_user["uid"]
        assert requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "curto"}).status_code == 422
        assert requests.post(f"{API}/mural", headers=h, json={"area": "outro", "text": "texto suficiente aqui"}).status_code == 422
        assert requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de advogado", "pro_id": "lw_nao"}).status_code == 404
        r = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de advogado para aposentadoria"})
        assert r.status_code == 200, r.text
        pid = r.json()["post_id"]
        assert requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ segundo pedido igual"}).status_code == 409
        # cancel + recreate
        assert requests.post(f"{API}/mural/{pid}/cancel", headers=h).status_code == 200
        assert requests.post(f"{API}/mural/{pid}/cancel", headers=h).status_code == 404
        r = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de advogado de novo", "pro_id": "lw_carlos_mendes"})
        assert r.status_code == 200
        pid2 = r.json()["post_id"]
        lm = requests.get(f"{API}/pro/mural", headers=lawyer_h)
        assert lm.status_code == 200 and any(p["post_id"] == pid2 for p in lm.json())
        assert all("user_id" not in p for p in lm.json())
        dm = requests.get(f"{API}/pro/mural", headers=doctor_h).json()
        assert not any(p["post_id"] == pid2 for p in dm)
        assert requests.post(f"{API}/pro/mural/{pid2}/accept", headers=doctor_h).status_code == 409
        assert requests.get(f"{API}/pro/mural", headers=h).status_code == 403
        r = requests.post(f"{API}/pro/mural/{pid2}/accept", headers=lawyer_h)
        assert r.status_code == 200
        assert requests.post(f"{API}/pro/mural/{pid2}/accept", headers=lawyer_h).status_code == 409
        u = run(lambda db: db.users.find_one({"user_id": uid}, {"_id": 0, "responsible_lawyer_id": 1, "lawyer_source": 1}))
        assert u["responsible_lawyer_id"] == "lw_carlos_mendes" and u["lawyer_source"] == "mural"
        opt = requests.get(f"{API}/legal-meetings/options", headers=h).json()
        assert opt["value"] == 200.0 and opt["options"]
        d = requests.get(f"{API}/directory", headers=h).json()
        assert any(p["post_id"] == pid2 and p["status"] == "aceito" for p in d["posts"])

    def test_mural_doctor_accept(self, test_user, doctor_h):
        h = test_user["h"]
        r = requests.post(f"{API}/mural", headers=h, json={"area": "medico", "text": "TEST_ preciso de laudo médico"})
        assert r.status_code == 200
        pid = r.json()["post_id"]
        assert requests.post(f"{API}/pro/mural/{pid}/accept", headers=doctor_h).status_code == 200
        lm = requests.get(f"{API}/pro/mural", headers=doctor_h).json()
        assert any(p["post_id"] == pid and p["status"] == "aceito" for p in lm)


# ---------- Valor do profissional
class TestProSettings:
    def test_lawyer_settings(self, lawyer_h, client_h):
        assert requests.put(f"{API}/pro/settings", headers=client_h, json={"price": 200}).status_code == 403
        r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 149.99})
        assert r.status_code == 400 and r.json()["detail"] == "valor_minimo_150"
        assert requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 200, "asaas_wallet_id": "xx"}).status_code == 400
        r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 200, "asaas_wallet_id": ""})  # mesmo valor atual
        assert r.status_code == 200 and r.json()["price"] == 200
        f = requests.get(f"{API}/lawyer/finance", headers=lawyer_h).json()
        assert f["price"] == 200 and f["min_price"] == 150 and "asaas_wallet_id" in f

    def test_doctor_settings(self, doctor_h):
        r = requests.put(f"{API}/pro/settings", headers=doctor_h, json={"price": 249})
        assert r.status_code == 400 and r.json()["detail"] == "valor_minimo_250"
        r = requests.put(f"{API}/pro/settings", headers=doctor_h, json={"price": 300, "asaas_wallet_id": ""})
        assert r.status_code == 200
        f = requests.get(f"{API}/doctor/finance", headers=doctor_h).json()
        assert f["price"] == 300 and f["min_price"] == 250 and "asaas_wallet_id" in f

    def test_laudo_offer_prices(self, client_h):
        d = requests.get(f"{API}/laudo/offer", headers=client_h).json()
        assert d["doctors"] and all("price" in x and x["options"] for x in d["doctors"])
        assert any(x["price"] == 300 for x in d["doctors"])


# ---------- Planos encerrados
class TestPlansClosed:
    def test_plan_options_closed(self, client_h):
        assert requests.get(f"{API}/plan-options", headers=client_h).json()["closed"] is True

    def test_adhesion_410(self, client_h):
        r = requests.post(f"{API}/adhesion", headers=client_h, json={"plan": "app", "accepted": True, "authorize_discount": True, "with_lawyer": False})
        assert r.status_code == 410 and r.json()["detail"] == "planos_encerrados", r.text

    def test_legal_lawyer_410(self, admin_h, client_h):
        uid = requests.get(f"{API}/auth/me", headers=client_h).json()["user_id"]
        r = requests.post(f"{API}/admin/clients/{uid}/legal-lawyer", headers=admin_h, json={"lawyer_id": "lw_carlos_mendes"})
        assert r.status_code == 410

    def test_close_all(self, admin_h, client_h):
        assert requests.post(f"{API}/admin/plans/close-all", headers=client_h).status_code in (401, 403)
        r = requests.post(f"{API}/admin/plans/close-all", headers=admin_h, timeout=120)
        assert r.status_code == 200, r.text
        print("close-all:", r.json())
        assert "closed" in r.json() and "cancelled_payments" in r.json()
        r2 = requests.post(f"{API}/admin/plans/close-all", headers=admin_h, timeout=120)
        assert r2.json()["closed"] == 0
