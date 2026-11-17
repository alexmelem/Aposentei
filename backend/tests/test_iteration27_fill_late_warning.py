# Iteration 27: /profile/extract (CTPS profissão, 8 doc cap) + _late_warning_once (20-day late warning). Run with -n 0.
import io, os, re, sys, json, uuid, subprocess
from datetime import datetime, timedelta, timezone
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient
from PIL import Image, ImageDraw, ImageFont
from zoneinfo import ZoneInfo

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TZ = ZoneInfo("America/Sao_Paulo")
CREATED = []


def _font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def _img(lines):
    im = Image.new("RGB", (1000, 140 + 60 * len(lines)), "white")
    d = ImageDraw.Draw(im)
    for i, t in enumerate(lines):
        d.text((40, 40 + 60 * i), t, fill="black", font=_font(34))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90); return b.getvalue()


def _signup(tag):
    email = f"test_iter27_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter27 {tag}"})
    assert r.status_code == 200, r.text
    d = r.json(); CREATED.append(d["user"]["user_id"])
    return {"uid": d["user"]["user_id"], "email": email, "h": {"Authorization": f"Bearer {d['session_token']}"}}


def _upload(u, content, kind, name="ctps.jpg"):
    r = requests.post(f"{API}/upload", headers=u["h"], data={"kind": kind}, files={"file": (name, content, "image/jpeg")})
    assert r.status_code == 200, r.text
    return r.json()["doc_id"]


@pytest.fixture(scope="session", autouse=True)
def cleanup():
    yield
    at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    for uid in CREATED:
        u = DB.users.find_one({"user_id": uid}, {"email": 1})
        if not u or not u["email"].startswith("test_iter27_"):
            continue
        for col in ("billings", "notifications", "adhesions", "cases", "triages", "documents", "legal_docs"):
            DB[col].delete_many({"user_id": uid})
        requests.delete(f"{API}/admin/clients/{uid}", headers={"Authorization": f"Bearer {at}"})


CTPS = ["CARTEIRA DE TRABALHO E PREVIDENCIA SOCIAL", "CONTRATO DE TRABALHO", "Empregador: TEST INDUSTRIA LTDA", "CNPJ 12.345.678/0001-90",
        "Cargo: AUXILIAR DE PRODUCAO", "Data admissao: 03/02/2020", "Data saida: ____"]


# ---- Profile extract (AI)
class TestExtract:
    def test_ctps_profissao(self):
        u = _signup("ctps")
        did = _upload(u, _img(CTPS), "cnis")
        r = requests.post(f"{API}/profile/extract", headers=u["h"], json={"doc_ids": [did]}, timeout=120)
        assert r.status_code == 200, r.text
        f = r.json()["fields"]
        print("CTPS fields:", f)
        assert "AUXILIAR" in (f.get("profissao") or "").upper()
        assert "PRODU" in f["profissao"].upper()
        doc = DB.documents.find_one({"doc_id": did}, {"_id": 0, "detected_type": 1})
        assert doc["detected_type"] == "ctps"

    def test_cap_8_docs(self):
        u = _signup("cap")
        did = _upload(u, _img(CTPS), "cnis")
        fake = [f"doc_TESTfake{i}" for i in range(8)]
        # CTPS at position 9 -> must be ignored
        r = requests.post(f"{API}/profile/extract", headers=u["h"], json={"doc_ids": fake + [did]}, timeout=60)
        assert r.status_code == 200
        assert r.json()["fields"] == {}
        assert DB.documents.find_one({"doc_id": did})["detected_type"] is None
        # CTPS at position 8 -> processed
        r = requests.post(f"{API}/profile/extract", headers=u["h"], json={"doc_ids": fake[:7] + [did]}, timeout=120)
        assert r.status_code == 200
        assert "AUXILIAR" in (r.json()["fields"].get("profissao") or "").upper()

    def test_other_user_doc_ignored(self):
        a = _signup("own"); b = _signup("other")
        did = _upload(a, _img(CTPS), "cnis")
        r = requests.post(f"{API}/profile/extract", headers=b["h"], json={"doc_ids": [did]}, timeout=60)
        assert r.status_code == 200 and r.json()["fields"] == {}

    def test_rg_plus_comprovante_and_save(self):
        u = _signup("rg")
        rg = _upload(u, _img(["REPUBLICA FEDERATIVA DO BRASIL", "CARTEIRA DE IDENTIDADE - REGISTRO GERAL", "Nome: JOANA TESTE DA SILVA",
                              "RG: 12.345.678-9", "CPF: 529.982.247-25", "Data de nascimento: 10/05/1960", "Naturalidade: SAO PAULO - SP"]), "rg", "rg.jpg")
        cp = _upload(u, _img(["CONTA DE ENERGIA ELETRICA", "Cliente: JOSE OUTRO NOME", "Rua das Flores, 123 - Apto 4", "Bairro Centro",
                              "Campinas - SP  CEP 13010-100"]), "comprovante", "luz.jpg")
        r = requests.post(f"{API}/profile/extract", headers=u["h"], json={"doc_ids": [rg, cp]}, timeout=180)
        assert r.status_code == 200
        f = r.json()["fields"]; print("RG+comp fields:", f)
        assert "JOANA" in f.get("name", "").upper()
        assert f.get("cpf") == "52998224725"
        assert f.get("cep") == "13010100"
        assert "CAMPINAS" in f.get("cidade", "").upper()
        assert f.get("uf") == "SP"
        body = {"name": f["name"], "cpf": f["cpf"], "rg": f.get("rg", ""), "nascimento": f.get("nascimento", ""), "profissao": "Auxiliar de produção",
                "cep": f["cep"], "logradouro": f.get("logradouro", "Rua das Flores"), "numero": f.get("numero", "123"), "bairro": f.get("bairro", "Centro"),
                "cidade": f["cidade"], "uf": f["uf"], "nacionalidade": "brasileira", "estado_civil": "casada", "complemento": ""}
        r = requests.put(f"{API}/profile", headers=u["h"], json=body)
        assert r.status_code == 200, r.text
        me = requests.get(f"{API}/auth/me", headers=u["h"]).json()
        assert me["cpf"] == "52998224725" and me["profissao"] == "Auxiliar de produção"


# ---- 20-day late warning loop
def _today():
    return datetime.now(TZ).date()


def _bill(uid, days_late, kind="parcela", accelerated=False):
    doc = {"user_id": uid, "billing_id": f"TEST_bill_{uuid.uuid4().hex[:8]}", "plan": "guiado", "total": 1621.0, "created_at": datetime.now(timezone.utc),
           "payments": [{"asaas_payment_id": f"demo_TEST{uuid.uuid4().hex[:8]}", "kind": kind, "installment_number": 1, "value": 135.08, "status": "OVERDUE",
                         "due_date": (_today() - timedelta(days=days_late)).isoformat(), "description": "TEST"},
                        {"asaas_payment_id": f"demo_TEST{uuid.uuid4().hex[:8]}", "kind": kind, "installment_number": 2, "value": 135.08, "status": "PENDING",
                         "due_date": (_today() + timedelta(days=10)).isoformat(), "description": "TEST"}]}
    if accelerated:
        doc["accelerated_at"] = datetime.now(timezone.utc)
    DB.billings.insert_one(doc)


def _run_late():
    r = subprocess.run([sys.executable, "/app/backend/tests/iter27_inproc.py", "late"], capture_output=True, text=True, timeout=120)
    m = re.search(r"RESULT(.*)", r.stdout)
    assert m, r.stdout + r.stderr
    return json.loads(m.group(1))["sent"]


def _warns(uid):
    return list(DB.notifications.find({"user_id": uid, "title": {"$regex": "Parcela atrasada"}}, {"_id": 0}))


class TestLateWarning:
    def test_late_warning_rules(self):
        limit = (_today() - timedelta(days=20)).isoformat()
        real = DB.billings.count_documents({"accelerated_at": None, "late_warned_at": None, "user_id": {"$nin": CREATED},
                                            "payments": {"$elemMatch": {"kind": "parcela", "status": "OVERDUE", "due_date": {"$lte": limit}}}})
        if real:
            pytest.skip(f"{real} real billing(s) would be warned - aborting to avoid touching real clients")
        a = _signup("late21"); b = _signup("late19"); c = _signup("accel"); d = _signup("late20"); e = _signup("multa")
        _bill(a["uid"], 21); _bill(b["uid"], 19); _bill(c["uid"], 21, accelerated=True); _bill(d["uid"], 20); _bill(e["uid"], 25, kind="multa")
        sent = _run_late()
        wa = _warns(a["uid"])
        assert len(wa) == 1, wa
        deadline = (_today() - timedelta(days=21) + timedelta(days=30)).strftime("%d/%m/%Y")
        print("Body:", wa[0]["body"])
        assert deadline in wa[0]["body"] and wa[0]["kind"] == "billing"
        assert "135,08" in wa[0]["body"]
        assert DB.billings.find_one({"user_id": a["uid"]})["late_warned_at"] is not None
        mails = [s for s in sent if s["to"] == a["email"]]
        print("mails to A:", mails)
        assert len(mails) <= 1
        assert len(_warns(d["uid"])) == 1  # exactly 20 days -> warns
        assert _warns(b["uid"]) == [] and DB.billings.find_one({"user_id": b["uid"]}).get("late_warned_at") is None
        assert _warns(c["uid"]) == [] and DB.billings.find_one({"user_id": c["uid"]}).get("late_warned_at") is None
        assert _warns(e["uid"]) == []
        # second run: no duplicate
        sent2 = _run_late()
        assert len(_warns(a["uid"])) == 1 and len(_warns(d["uid"])) == 1
        assert not [s for s in sent2 if s["to"] in (a["email"], d["email"])]
        # B gets to 21 days -> warned on next run
        DB.billings.update_one({"user_id": b["uid"]}, {"$set": {"payments.0.due_date": (_today() - timedelta(days=21)).isoformat()}})
        _run_late()
        assert len(_warns(b["uid"])) == 1
