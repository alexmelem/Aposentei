# Iteration 24: card options (1x desconto, 2x/3x juros), profile extract (Gemini vision), contrato empresa de apoio administrativo,
# admin cnis-support + config validation, CNIS retirement alert (DATA_REGRA), _retirement_alerts_once, auxílio-doença prices
import io, os, sys, json, time, uuid, asyncio, requests, pytest
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient
from reportlab.pdfgen import canvas

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
STATE = {}
PAY = f"pay_TEST_{uuid.uuid4().hex[:8]}"

CNIS_LINES = [
    "INSTITUTO NACIONAL DO SEGURO SOCIAL - CNIS - Extrato Previdenciario",
    "Nome: JOSE TESTE  CPF: 529.982.247-25  Data de nascimento: 10/03/1968",
    "Seq 1  Empresa: VIACAO ONIBUS SAO PAULO LTDA  CNPJ 12.345.678/0001-90",
    "Data Inicio 01/02/1988  Data Fim 31/12/1994  Ocupacao CBO 7824 Motorista de onibus",
    "Seq 2  Empresa: COMERCIO DE ALIMENTOS BOM PRECO LTDA  CNPJ 98.765.432/0001-10",
    "Data Inicio 01/03/1995  Data Fim 30/06/2010  Ocupacao CBO 4110 Auxiliar administrativo",
    "Seq 3  CONTRIBUINTE INDIVIDUAL  Data Inicio 01/07/2010  Data Fim 31/12/2025",
    "Remuneracoes registradas mensalmente sem pendencias.",
]


def _pdf(lines):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    y = 800
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 18
    c.save()
    return b.getvalue()


def _rg_png():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1000, 420), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception:
        f = ImageFont.load_default(size=34)
    d.text((30, 30), "REPUBLICA FEDERATIVA DO BRASIL - CARTEIRA DE IDENTIDADE", fill="black", font=f)
    d.text((30, 130), "NOME: JOSE TESTE", fill="black", font=f)
    d.text((30, 210), "CPF 529.982.247-25", fill="black", font=f)
    d.text((30, 290), "RG 12.345.678-9   NASC 10/03/1968", fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def _login(email, pw):
    return {"Authorization": f"Bearer {requests.post(f'{API}/auth/login', json={'email': email, 'password': pw}).json()['session_token']}"}


@pytest.fixture(scope="module")
def u():
    email = f"test_iter24_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter24"}).json()
    uid = d["user"]["user_id"]
    h = {"Authorization": f"Bearer {d['session_token']}"}
    tid = f"TEST_tri_{uuid.uuid4().hex[:8]}"
    DB.triages.insert_one({"triage_id": tid, "user_id": uid, "answers": {"sexo": "M"}, "recommended_benefit": "auxilio_doenca",
                           "ai_result": {"benefit_key": "auxilio_doenca", "elegivel": True}, "created_at": datetime.now(timezone.utc)})
    DB.billings.insert_one({"user_id": uid, "asaas_customer_id": "cus_fake", "TEST": True, "created_at": datetime.now(timezone.utc),
                            "payments": [{"asaas_payment_id": PAY, "value": 1000, "status": "PENDING", "due_date": "2026-12-10", "kind": "parcela",
                                          "installment_number": 1, "description": "teste"}]})
    STATE.update(uid=uid, h=h, email=email, tid=tid)
    with open("/tmp/iter24_user.json", "w") as fh:
        json.dump({"email": email, "password": "Teste123!", "user_id": uid, "pay": PAY}, fh)
    yield STATE
    if os.environ.get("KEEP_ITER24"):
        return
    DB.triages.delete_many({"triage_id": tid})
    DB.billings.delete_many({"user_id": uid, "TEST": True})
    DB.retirement_alerts.delete_many({"user_id": uid})
    DB.notifications.delete_many({"user_id": uid})
    at = _login("alexmelem@hotmail.com", "Melem2003!")
    requests.delete(f"{API}/admin/clients/{uid}", headers=at)


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


# --- Card options
class TestCard:
    def test_options(self, u):
        r = requests.get(f"{API}/billing/card/{PAY}/options", headers=u["h"])
        assert r.status_code == 200, r.text
        d = r.json()
        o = {x["n"]: x for x in d["options"]}
        assert d["value"] == 1000
        assert o[1]["total"] == 900.0 and o[1]["discount_pct"] == 10 and o[1]["interest"] == 0
        for n in (2, 3):
            assert o[n]["total"] > 1000 and o[n]["interest"] > 0 and o[n]["discount_pct"] == 0
            assert abs(o[n]["installment"] * n - o[n]["total"]) < 0.02
        print("card options", d)

    def test_options_404_other_payment(self, u):
        assert requests.get(f"{API}/billing/card/pay_nope_x/options", headers=u["h"]).status_code == 404

    def test_invalid_installments_no_asaas(self, u):
        r = requests.post(f"{API}/billing/card/{PAY}", headers=u["h"], json={"installments": 9})
        assert r.status_code == 400 and r.json()["detail"] == "parcelas_invalidas", r.text
        row = DB.billings.find_one({"user_id": u["uid"]})["payments"][0]
        assert row["asaas_payment_id"] == PAY and row["status"] == "PENDING"


# --- Profile extract + PUT nascimento
class TestProfile:
    def test_extract_rg(self, u):
        up = requests.post(f"{API}/upload", headers=u["h"], files={"file": ("TEST_rg.png", _rg_png(), "image/png")}, data={"kind": "rg"})
        assert up.status_code in (200, 201), up.text
        doc_id = up.json()["doc_id"]
        r = requests.post(f"{API}/profile/extract", headers=u["h"], json={"doc_ids": [doc_id]}, timeout=120)
        assert r.status_code == 200, r.text
        f = r.json()["fields"]
        print("extract", f)
        assert "JOSE" in f.get("name", "").upper()
        assert f.get("cpf") == "52998224725"

    def test_put_nascimento(self, u):
        r = requests.put(f"{API}/profile", headers=u["h"], json={"nascimento": "10/03/1968", "cpf": "52998224725", "name": "TEST_Iter24 Jose",
                                                                "rg": "12.345.678-9", "cidade": "Belém", "endereco": "Rua Teste, 1"})
        assert r.status_code == 200, r.text
        assert DB.users.find_one({"user_id": u["uid"]})["nascimento"] == "10/03/1968"


# --- Plans (auxílio-doença) + contract PDFs
class TestContract:
    def test_plan_options_ad(self, u):
        d = requests.get(f"{API}/plan-options", headers=u["h"]).json()
        assert d["benefit"] == "auxilio_doenca"
        assert d["options"]["app"]["total"] == 1621 and d["options"]["app"]["n"] == 1
        assert d["options"]["lawyer"]["total"] == 3242 and d["options"]["lawyer"]["n"] == 2

    def test_generate_and_check_pdfs(self, u):
        from pypdf import PdfReader
        r = requests.post(f"{API}/adhesion", headers=u["h"], json={"with_lawyer": True, "accepted": True, "authorize_discount": True})
        assert r.status_code == 200, r.text
        assert r.json().get("price") in (3242, 3242.0, None)
        r = requests.post(f"{API}/legal-docs/generate", headers=u["h"], timeout=60)
        assert r.status_code == 200, r.text
        docs = {d["kind"]: d["doc_id"] for d in r.json()["documents"]}
        assert "contrato_adesao" in docs and "procuracao" in docs

        def text(kind):
            b = requests.get(f"{API}/files/{docs[kind]}", headers=u["h"]).content
            return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages).replace("\n", " ")
        c = text("contrato_adesao")
        low = c.lower()
        for s in ("apoio administrativo", "30%", "50%", "vencidas antecipadamente", "Meu INSS", "29.242.165/0001-51", "Alex Albuquerque Jorge Melem"):
            assert s.lower() in low, f"missing {s}"
        assert "oab" not in low and "escritório" not in low, "contract mentions OAB/escritório"
        assert "3.242" in c
        p = text("procuracao")
        assert "OUTORGADA" in p and "apoio administrativo" in p.lower() and "29.242.165/0001-51" in p
        assert "oab" not in p.lower() and "escritório" not in p.lower()


# --- Admin
class TestAdmin:
    def test_cnis_support_list(self, admin_h, u):
        r = requests.get(f"{API}/admin/cnis-support", headers=admin_h)
        assert r.status_code == 200 and isinstance(r.json(), list)
        assert requests.get(f"{API}/admin/cnis-support", headers=u["h"]).status_code == 403

    def test_config_validation(self, admin_h):
        for k, v in (("card_max_installments", 0), ("card_max_installments", 13), ("card_interest_pct", 25), ("card_interest_pct", "abc")):
            r = requests.put(f"{API}/admin/config", headers=admin_h, json={k: v})
            assert r.status_code == 400 and r.json()["detail"] == f"{k}_invalido", (k, v, r.text)
        cfg = requests.get(f"{API}/admin/config", headers=admin_h).json()
        for k in ("company_cnpj", "company_rep_name", "company_rep_cpf", "card_max_installments", "card_interest_pct", "price_cnis_support"):
            assert k in cfg, k
        r = requests.put(f"{API}/admin/config", headers=admin_h, json={"card_interest_pct": cfg["card_interest_pct"], "card_max_installments": cfg["card_max_installments"]})
        assert r.status_code == 200


# --- CNIS retirement alert
class TestRetirementAlert:
    def test_analyze_saves_alert(self, u):
        up = requests.post(f"{API}/upload", headers=u["h"], files={"file": ("TEST_cnis.pdf", _pdf(CNIS_LINES), "application/pdf")}, data={"kind": "cnis"})
        doc = up.json()["doc_id"]
        r = requests.post(f"{API}/cnis/analyze/{doc}", headers=u["h"], json={"sexo": "M", "vinculos": [
            {"empresa": "VIACAO ONIBUS SAO PAULO LTDA", "inicio": "01/02/1988", "fim": "31/12/1994", "funcao": "Motorista de ônibus", "confirmado": True}]},
            stream=True, timeout=240)
        txt = "".join(ln[6:] for ln in r.iter_lines(decode_unicode=True) if ln and ln.startswith("data: "))
        print(txt[-300:])
        assert "DATA_REGRA" in txt
        time.sleep(1)
        a = DB.retirement_alerts.find_one({"user_id": u["uid"]}, {"_id": 0})
        print("alert", a)
        assert a and len(a["date"]) == 10 and a["rule"]
        s = requests.get(f"{API}/cnis/support", headers=u["h"]).json()
        assert s["alert"]["date"] == a["date"]

    def test_alerts_once(self, u):
        sys.path.insert(0, "/app/backend")
        import server
        today = datetime.now(server.TZ).date().isoformat()  # app timezone (UTC date can be one day ahead)
        DB.retirement_alerts.update_one({"user_id": u["uid"]}, {"$set": {"user_id": u["uid"], "date": today, "rule": "TEST regra pontos", "notified": False}}, upsert=True)
        asyncio.run(server._retirement_alerts_once())
        a = DB.retirement_alerts.find_one({"user_id": u["uid"]})
        assert a["notified"] is True
        n = DB.notifications.find_one({"user_id": u["uid"], "title": {"$regex": "aposentadoria"}})
        assert n and "TEST regra pontos" in n["body"]
