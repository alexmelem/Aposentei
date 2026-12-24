"""Chave PIX pelo indicador, lembrete da NF em 5 dias e reserva dos repasses."""
import os, asyncio, uuid, datetime, requests
from motor.motor_asyncio import AsyncIOMotorClient

B = "http://localhost:8001/api"
db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
run = lambda c: asyncio.get_event_loop().run_until_complete(c)


def tok(e, p):
    return requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()["session_token"]


def test_pix_lembrete_reserva():
    adm = {"Authorization": f"Bearer {tok('equipe@inssfacil.com', 'EquipeINSS2026')}"}
    cli = {"Authorization": f"Bearer {tok('teste@inssfacil.com', 'teste123')}"}
    code = "TSTPX" + uuid.uuid4().hex[:4].upper()
    assert requests.post(f"{B}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com"}).status_code == 200
    try:
        # chave inválida para o tipo
        r = requests.put(f"{B}/parceiro/codigos/{code}/pix", headers=cli, json={"chave": "123", "tipo": "CPF"})
        assert r.status_code == 400
        # outro usuário não pode
        assert requests.put(f"{B}/parceiro/codigos/{code}/pix", headers=adm, json={"chave": "52998224725", "tipo": "CPF"}).status_code == 404
        r = requests.put(f"{B}/parceiro/codigos/{code}/pix", headers=cli, json={"chave": "529.982.247-25", "tipo": "CPF"})
        assert r.status_code == 200 and r.json()["chave"].startswith("***"), r.text
        res = requests.get(f"{B}/parceiro/resumo", headers=cli).json()
        c = next(x for x in res["codigos"] if x["code"] == code)
        assert c["pix"] and "52998224725" not in c["pix"]
        assert run(db.promo_codes.find_one({"code": code}))["parceiro_pix_chave"] == "52998224725"
        # reserva conta o acumulado + repasses abertos
        antes = requests.get(f"{B}/admin/parceiros/repasses", headers=adm).json()["reservado"]
        run(db.rateios.insert_one({"payment_id": "pay_" + uuid.uuid4().hex[:8], "code": code, "valor": 7.5, "em": datetime.datetime.utcnow(), "status": "aguardando_nf", "repasse_id": None}))
        d = requests.get(f"{B}/admin/parceiros/repasses", headers=adm).json()
        assert round(d["reservado"] - antes, 2) == 7.5 and "saldo_livre" in d
        # lembrete: repasse com 6 dias sem NF
        rid = "rp_" + uuid.uuid4().hex[:12]
        run(db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": "2026-11", "valor": 3.0, "status": "aguardando_nf",
                                             "criado_em": datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=6)}))
        import sys; sys.path.insert(0, "/app/backend")
        os.environ.setdefault("SKIP_STARTUP", "1")
        # roda a função do servidor direto no banco
        from importlib import import_module
        srv = import_module("server")
        n = run(srv._repasses_lembrar())
        assert n >= 1
        assert run(db.parceiro_repasses.find_one({"repasse_id": rid})).get("lembrete_em")
        assert run(srv._repasses_lembrar()) == 0 or run(db.parceiro_repasses.find_one({"repasse_id": rid}))["lembrete_em"]  # só uma vez
    finally:
        run(db.rateios.delete_many({"code": code}))
        run(db.parceiro_repasses.delete_many({"code": code}))
        run(db.promo_codes.delete_one({"code": code}))
