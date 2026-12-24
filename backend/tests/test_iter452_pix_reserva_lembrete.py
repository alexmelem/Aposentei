"""Iter 452: chave PIX pelo indicador (PUT /parceiro/codigos/{code}/pix), reserva dos repasses e lembrete da NF (5 dias)."""
import os, sys, asyncio, uuid, datetime
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
NOW = lambda: datetime.datetime.now(datetime.timezone.utc)


def tok(e, p):
    r = requests.post(f"{BASE}/auth/login", json={"email": e, "password": p}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {e}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def ctx():
    adm = tok("equipe@inssfacil.com", "EquipeINSS2026")
    cli = tok("teste@inssfacil.com", "teste123")
    code = "TSTI452" + uuid.uuid4().hex[:4].upper()
    r = requests.post(f"{BASE}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["parceiro_user_id"], "parceiro_user_id não resolvido para teste@inssfacil.com"
    yield {"adm": adm, "cli": cli, "code": code, "uid": r.json()["parceiro_user_id"]}
    db.rateios.delete_many({"code": code})
    db.parceiro_repasses.delete_many({"code": code})
    db.promo_codes.delete_one({"code": code})


# --- PIX pelo indicador
class TestPix:
    def test_sem_login_401(self, ctx):
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code']}/pix", json={"chave": "52998224725", "tipo": "CPF"})
        assert r.status_code in (401, 403)

    def test_outro_usuario_404(self, ctx):
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code']}/pix", headers=ctx["adm"], json={"chave": "52998224725", "tipo": "CPF"})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "RP-01"

    @pytest.mark.parametrize("chave,tipo", [("123", "CPF"), ("1234567890123", "CNPJ"), ("semarroba.com", "EMAIL"), ("119", "PHONE"), ("nao-e-uuid", "EVP")])
    def test_chave_invalida_400(self, ctx, chave, tipo):
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code']}/pix", headers=ctx["cli"], json={"chave": chave, "tipo": tipo})
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "RP-06", r.text

    def test_tipo_invalido_422(self, ctx):
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code']}/pix", headers=ctx["cli"], json={"chave": "52998224725", "tipo": "XYZ"})
        assert r.status_code == 422

    @pytest.mark.parametrize("chave,tipo,salvo", [
        ("Fulano@Exemplo.com", "EMAIL", "fulano@exemplo.com"),
        ("(11) 98765-4321", "PHONE", "11987654321"),
        ("12.345.678/0001-95", "CNPJ", "12345678000195"),
        ("123e4567-e89b-12d3-a456-426614174000", "EVP", "123e4567-e89b-12d3-a456-426614174000"),
        ("529.982.247-25", "CPF", "52998224725"),
    ])
    def test_salva_normaliza_mascara(self, ctx, chave, tipo, salvo):
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code'].lower()}/pix", headers=ctx["cli"], json={"chave": chave, "tipo": tipo})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["tipo"] == tipo and salvo not in j["chave"] and "•••" in j["chave"] or j["chave"].startswith("***")
        doc = db.promo_codes.find_one({"code": ctx["code"]})
        assert doc["parceiro_pix_chave"] == salvo and doc["parceiro_pix_tipo"] == tipo and doc.get("pix_por") == "parceiro"
        res = requests.get(f"{BASE}/parceiro/resumo", headers=ctx["cli"]).json()
        c = next(x for x in res["codigos"] if x["code"] == ctx["code"])
        assert c["pix"] == j["chave"] and c["pix_tipo"] == tipo

    def test_sem_pix_tenta_pagar(self, ctx):
        rid = "rp_TEST" + uuid.uuid4().hex[:8]
        db.parceiro_repasses.insert_one({"repasse_id": rid, "code": ctx["code"], "mes": "2026-11", "valor": 1.0, "status": "sem_pix", "criado_em": NOW(), "parceiro_user_id": ctx["uid"]})
        r = requests.put(f"{BASE}/parceiro/codigos/{ctx['code']}/pix", headers=ctx["cli"], json={"chave": "52998224725", "tipo": "CPF"}, timeout=60)
        assert r.status_code == 200 and "pagos" in r.json()
        st = db.parceiro_repasses.find_one({"repasse_id": rid})["status"]
        assert st in ("pago", "erro_pix"), st  # sandbox sem saldo -> erro_pix esperado
        rr = requests.get(f"{BASE}/parceiro/resumo", headers=ctx["cli"]).json()
        rep = next(x for x in next(c for c in rr["codigos"] if c["code"] == ctx["code"])["repasses"] if x["repasse_id"] == rid)
        assert rep["erro"] is None  # erro do Asaas não vaza para o indicador


# --- Reserva dos repasses
class TestReserva:
    def test_reserva_soma(self, ctx):
        adm = ctx["adm"]
        r0 = requests.get(f"{BASE}/admin/parceiros/repasses", headers=adm, timeout=60)
        assert r0.status_code == 200
        d0 = r0.json()
        for k in ("reservado", "saldo_asaas", "saldo_livre"):
            assert k in d0
        db.rateios.insert_one({"payment_id": "pay_TEST" + uuid.uuid4().hex[:8], "code": ctx["code"], "valor": 7.25, "em": NOW(), "status": "aguardando_nf", "repasse_id": None})
        db.rateios.insert_one({"payment_id": "pay_TEST" + uuid.uuid4().hex[:8], "code": ctx["code"], "valor": 100.0, "em": NOW(), "status": "pago", "repasse_id": "rp_x"})
        db.parceiro_repasses.insert_one({"repasse_id": "rp_TEST" + uuid.uuid4().hex[:8], "code": ctx["code"], "mes": "2026-10", "valor": 2.5, "status": "nf_recebida", "criado_em": NOW()})
        db.parceiro_repasses.insert_one({"repasse_id": "rp_TEST" + uuid.uuid4().hex[:8], "code": ctx["code"], "mes": "2026-09", "valor": 50.0, "status": "pago", "criado_em": NOW()})
        d1 = requests.get(f"{BASE}/admin/parceiros/repasses", headers=adm, timeout=60).json()
        assert round(d1["reservado"] - d0["reservado"], 2) == 9.75, (d0["reservado"], d1["reservado"])
        if d1["saldo_asaas"] is not None:
            assert d1["saldo_livre"] == round(d1["saldo_asaas"] - d1["reservado"], 2)

    def test_reserva_so_equipe(self, ctx):
        assert requests.get(f"{BASE}/admin/parceiros/repasses", headers=ctx["cli"]).status_code in (401, 403)


# --- Lembrete da NF (uma vez, depois de 5 dias)
class TestLembrete:
    def test_lembrete_uma_vez(self, ctx):
        sys.path.insert(0, "/app/backend")
        import server as srv
        from motor.motor_asyncio import AsyncIOMotorClient
        velho, novo = "rp_TEST" + uuid.uuid4().hex[:8], "rp_TEST" + uuid.uuid4().hex[:8]
        db.parceiro_repasses.insert_one({"repasse_id": velho, "code": ctx["code"], "mes": "2026-11", "valor": 3.0, "status": "aguardando_nf", "criado_em": NOW() - datetime.timedelta(days=6), "parceiro_user_id": ctx["uid"]})
        db.parceiro_repasses.insert_one({"repasse_id": novo, "code": ctx["code"], "mes": "2026-11", "valor": 3.0, "status": "aguardando_nf", "criado_em": NOW() - datetime.timedelta(days=4), "parceiro_user_id": ctx["uid"]})
        n_antes = db.notifications.count_documents({"user_id": ctx["uid"], "title": "Lembrete: envie a nota fiscal"}) if "notifications" in db.list_collection_names() else None
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        srv.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        n1 = loop.run_until_complete(srv._repasses_lembrar())
        assert n1 >= 1
        l1 = db.parceiro_repasses.find_one({"repasse_id": velho}).get("lembrete_em")
        assert l1 is not None
        assert db.parceiro_repasses.find_one({"repasse_id": novo}).get("lembrete_em") is None  # <5 dias: ainda não
        loop.run_until_complete(srv._repasses_lembrar())
        assert db.parceiro_repasses.find_one({"repasse_id": velho})["lembrete_em"] == l1  # só uma vez
        if n_antes is not None:
            assert db.notifications.count_documents({"user_id": ctx["uid"], "title": "Lembrete: envie a nota fiscal"}) == n_antes + 1
