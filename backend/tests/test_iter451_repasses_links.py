"""Iter451: short test links (aposenteiapp.com.br/api/t/XXXXXX) + message, promo code rename, partner payouts gated by NF."""
import os, re, uuid, asyncio
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
CURTO_RE = re.compile(r"^https://aposenteiapp\.com\.br/api/web/t/[A-Z2-9]{6}$")


def run(c):
    return c  # pymongo is sync


def mdb():
    return MongoClient(os.environ["MONGO_URL"])[os.environ['DB_NAME']]


def tok(email, senha):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": senha}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    j = r.json()
    return j.get("session_token") or j.get("token") or j.get("access_token")


@pytest.fixture(scope="module")
def adm():
    return {"Authorization": f"Bearer {tok('equipe@inssfacil.com', 'EquipeINSS2026')}"}


@pytest.fixture(scope="module")
def cli():
    return {"Authorization": f"Bearer {tok('teste@inssfacil.com', 'teste123')}"}


# ---------- Teste grátis: link curto + mensagem
class TestTesteLinks:
    def test_create_with_message_short_url_and_redirect(self, adm):
        r = requests.post(f"{BASE}/admin/teste-links", headers=adm, json={"perfil": "todos", "dias": 30, "creditos": 10, "nome": "TEST_iter451", "mensagem": "TEST_ Oi!\nTeste o app"})
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert CURTO_RE.match(url), url
        c = url.rsplit("/", 1)[1]
        rr = requests.get(f"{BASE}/web/t/{c}", allow_redirects=False)
        assert rr.status_code == 302 and f"/api/web/teste/{r.json()['token']}" in rr.headers["location"]
        rl = requests.get(f"{BASE}/web/t/{c.lower()}", allow_redirects=False)  # lowercase also works
        assert rl.status_code == 302 and "/api/web/teste/" in rl.headers["location"]
        lst = requests.get(f"{BASE}/admin/teste-links", headers=adm).json()["links"]
        mine = next(x for x in lst if x["token"] == r.json()["token"])
        assert mine["mensagem"] == "TEST_ Oi!\nTeste o app" and mine["url"] == url
        assert all(CURTO_RE.match(x["url"]) for x in lst), [x["url"] for x in lst if not CURTO_RE.match(x["url"])]
        run(mdb().teste_links.delete_one({"token": r.json()["token"]}))

    def test_unknown_short_code_redirects_home(self):
        rr = requests.get(f"{BASE}/t/ZZZZZ9", allow_redirects=False)
        assert rr.status_code == 302 and rr.headers["location"].endswith("/api/web/")

    def test_message_too_long_422(self, adm):
        r = requests.post(f"{BASE}/admin/teste-links", headers=adm, json={"perfil": "todos", "dias": 30, "mensagem": "x" * 1501})
        assert r.status_code == 422

    def test_requires_admin(self, cli):
        assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "todos"}).status_code in (401, 403)
        assert requests.get(f"{BASE}/admin/teste-links", headers=cli).status_code in (401, 403)


# ---------- Código personalizado (renomear) + repasse com NF
class TestPromoRenameAndRepasse:
    def test_full_flow(self, adm, cli):
        db = mdb()
        uid = requests.get(f"{BASE}/auth/me", headers=cli).json().get("user_id")
        code = "TST" + uuid.uuid4().hex[:5].upper()
        other = "TST" + uuid.uuid4().hex[:5].upper()
        fake_uid = "TEST_u_" + uuid.uuid4().hex[:8]
        pid = "TEST_pay_" + uuid.uuid4().hex[:8]
        novo = code + "VIP"
        rid = None
        try:
            r = requests.post(f"{BASE}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com",
                                                                            "parceiro_nome": "TEST Maria", "parceiro_pix_chave": "TEST_chave_invalida@x.com", "parceiro_pix_tipo": "EMAIL"})
            assert r.status_code == 200, r.text
            assert r.json()["parceiro_pix_chave"] == "test_chave_invalida@x.com" and r.json()["parceiro_user_id"] == uid
            assert requests.post(f"{BASE}/admin/promo-codes", headers=adm, json={"code": other, "pct": 5}).status_code == 200
            run(db.users.insert_one({"user_id": fake_uid, "email": f"{fake_uid}@exemplo.com", "name": "TEST Cliente", "promo_code": code}))
            run(db.rateios.insert_one({"payment_id": pid, "code": code, "valor": 12.5, "cliente_ref": fake_uid, "em": __import__("datetime").datetime.utcnow(), "status": "aguardando_nf", "repasse_id": None}))
            # rename conflicts / validation
            assert requests.patch(f"{BASE}/admin/promo-codes/{code}", headers=adm, json={"novo_code": other}).status_code == 409
            assert requests.patch(f"{BASE}/admin/promo-codes/{code}", headers=adm, json={"novo_code": "AB"}).status_code == 400
            assert requests.patch(f"{BASE}/admin/promo-codes/NOPE{code}", headers=adm, json={"novo_code": novo + "Z"}).status_code == 404
            assert requests.patch(f"{BASE}/admin/promo-codes/{code}", headers=cli, json={"novo_code": novo}).status_code in (401, 403)
            r = requests.patch(f"{BASE}/admin/promo-codes/{code}", headers=adm, json={"novo_code": novo.lower()})
            assert r.status_code == 200 and r.json()["code"] == novo, r.text
            lst = requests.get(f"{BASE}/admin/promo-codes", headers=adm).json()
            assert any(p["code"] == novo and p["clientes"] == 1 for p in lst) and not any(p["code"] == code for p in lst)
            assert run(db.users.find_one({"user_id": fake_uid}))["promo_code"] == novo
            assert run(db.rateios.find_one({"payment_id": pid}))["code"] == novo
            # partner report: acumulando
            res = requests.get(f"{BASE}/parceiro/resumo", headers=cli).json()
            c = next(x for x in res["codigos"] if x["code"] == novo)
            assert c["acumulando"] == 12.5 and c["repasses"] == []
            assert requests.get(f"{BASE}/admin/parceiros/repasses", headers=adm).json()["acumulando"].get(novo) == 12.5
            # close month
            r = requests.post(f"{BASE}/admin/parceiros/repasses/fechar", headers=adm)
            assert r.status_code == 200 and r.json()["criados"] >= 1
            rep = run(db.parceiro_repasses.find_one({"code": novo}))
            rid = rep["repasse_id"]
            assert rep["status"] == "aguardando_nf" and rep["valor"] == 12.5
            assert requests.post(f"{BASE}/admin/parceiros/repasses/fechar", headers=adm).json()["criados"] == 0 or run(db.parceiro_repasses.count_documents({"code": novo})) == 1
            assert requests.post(f"{BASE}/admin/parceiros/repasses/{rid}/pagar", headers=adm).status_code == 409
            assert requests.get(f"{BASE}/admin/parceiros/repasses/{rid}/nf", headers=adm).status_code == 404
            res = requests.get(f"{BASE}/parceiro/resumo", headers=cli).json()
            c = next(x for x in res["codigos"] if x["code"] == novo)
            assert c["acumulando"] == 0 and c["repasses"][0]["status"] == "aguardando_nf"
            # non-owner (admin account) cannot upload; wrong type rejected
            assert requests.post(f"{BASE}/parceiro/repasses/{rid}/nf", headers=adm, files={"file": ("nf.pdf", b"%PDF-1.4", "application/pdf")}).status_code == 404
            assert requests.post(f"{BASE}/parceiro/repasses/{rid}/nf", headers=cli, files={"file": ("nf.txt", b"hi", "text/plain")}).status_code == 415
            # owner uploads NF -> PIX attempt (invalid key: erro_pix expected in preview)
            r = requests.post(f"{BASE}/parceiro/repasses/{rid}/nf", headers=cli, files={"file": ("nf.png", b"\x89PNG\r\n\x1a\nTEST", "image/png")}, timeout=60)
            assert r.status_code == 200, r.text
            print("status after NF:", r.json()["status"], r.json().get("erro"))
            assert r.json()["status"] in ("pago", "erro_pix", "sem_pix", "nf_em_analise") and r.json()["nf_nome"] == "nf.png"
            g = requests.get(f"{BASE}/admin/parceiros/repasses/{rid}/nf", headers=adm)
            assert g.status_code == 200 and g.headers["content-type"].startswith("image/png") and g.content.startswith(b"\x89PNG")
            if r.json()["status"] != "pago":
                rp = requests.post(f"{BASE}/admin/parceiros/repasses/{rid}/pagar", headers=adm, timeout=60)
                assert rp.status_code == 200 and rp.json()["status"] in ("erro_pix", "sem_pix", "pago", "nf_em_analise"), rp.text
        finally:
            run(db.users.delete_one({"user_id": fake_uid}))
            run(db.rateios.delete_one({"payment_id": pid}))
            if rid:
                run(db.parceiro_repasses.delete_one({"repasse_id": rid}))
            run(db.promo_codes.delete_one({"code": novo}))
            run(db.promo_codes.delete_one({"code": code}))
            run(db.promo_codes.delete_one({"code": other}))
            run(db.notifications.delete_many({"user_id": uid, "title": {"$in": ["Envie a nota fiscal do seu repasse", "Repasse pago"]}, "body": {"$regex": novo}}))

    def test_admin_repasses_requires_admin(self, cli):
        assert requests.get(f"{BASE}/admin/parceiros/repasses", headers=cli).status_code in (401, 403)
        assert requests.post(f"{BASE}/admin/parceiros/repasses/fechar", headers=cli).status_code in (401, 403)
