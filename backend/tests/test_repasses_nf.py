"""Repasse ao indicador só com NF; código personalizado; link curto e mensagem do teste grátis."""
import os, asyncio, requests, uuid
from motor.motor_asyncio import AsyncIOMotorClient

B = "http://localhost:8001/api"
db = AsyncIOMotorClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]


def tok(email, senha):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": senha})
    r.raise_for_status()
    j = r.json()
    return j.get("session_token") or j.get("token") or j.get("access_token")


def run(c):
    return asyncio.get_event_loop().run_until_complete(c)


def test_fluxo():
    adm = {"Authorization": f"Bearer {tok('equipe@inssfacil.com', 'EquipeINSS2026')}"}
    cli_tok = tok("teste@inssfacil.com", "teste123")
    cli = {"Authorization": f"Bearer {cli_tok}"}
    me = requests.get(f"{B}/auth/me", headers=cli).json()
    uid = me.get("user_id") or me.get("user", {}).get("user_id")
    code = "TST" + uuid.uuid4().hex[:5].upper()
    r = requests.post(f"{B}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "Maria"})
    assert r.status_code == 200, r.text
    # cliente indicado (o próprio usuário de teste, só para o teste) paga R$ 100
    run(db.users.update_one({"user_id": uid}, {"$set": {"promo_code": code}}))
    pid = "pay_" + uuid.uuid4().hex[:8]
    import sys; sys.path.insert(0, "/app/backend")
    # simula webhook gravando o rateio pendente
    run(db.rateios.insert_one({"payment_id": pid, "code": code, "valor": 10.0, "cliente_ref": uid, "em": __import__("datetime").datetime.utcnow(), "status": "aguardando_nf", "repasse_id": None}))
    # código personalizado
    novo = code + "X"
    r = requests.patch(f"{B}/admin/promo-codes/{code}", headers=adm, json={"novo_code": novo})
    assert r.status_code == 200 and r.json()["code"] == novo, r.text
    assert run(db.rateios.find_one({"payment_id": pid}))["code"] == novo
    assert run(db.users.find_one({"user_id": uid}))["promo_code"] == novo
    r = requests.get(f"{B}/admin/parceiros/repasses", headers=adm)
    assert r.json()["acumulando"].get(novo) == 10.0
    r = requests.post(f"{B}/admin/parceiros/repasses/fechar", headers=adm)
    assert r.json()["criados"] >= 1
    rep = run(db.parceiro_repasses.find_one({"code": novo}))
    assert rep["status"] == "aguardando_nf" and rep["valor"] == 10.0
    # sem NF a equipe não consegue pagar
    r = requests.post(f"{B}/admin/parceiros/repasses/{rep['repasse_id']}/pagar", headers=adm)
    assert r.status_code == 409
    # relatório do indicador mostra o repasse
    res = requests.get(f"{B}/parceiro/resumo", headers=cli).json()
    c = next(x for x in res["codigos"] if x["code"] == novo)
    assert c["repasses"][0]["status"] == "aguardando_nf"
    # NF enviada: sem chave PIX -> sem_pix
    r = requests.post(f"{B}/parceiro/repasses/{rep['repasse_id']}/nf", headers=cli, files={"file": ("nf.pdf", b"%PDF-1.4 teste", "application/pdf")})
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("sem_pix", "pago", "erro_pix", "nf_em_analise")
    assert requests.get(f"{B}/admin/parceiros/repasses/{rep['repasse_id']}/nf", headers=adm).status_code == 200
    # limpeza
    run(db.users.update_one({"user_id": uid}, {"$unset": {"promo_code": ""}}))
    run(db.rateios.delete_many({"code": novo}))
    run(db.parceiro_repasses.delete_many({"code": novo}))
    run(db.promo_codes.delete_one({"code": novo}))


def test_link_teste_curto_e_mensagem():
    adm = {"Authorization": f"Bearer {tok('equipe@inssfacil.com', 'EquipeINSS2026')}"}
    r = requests.post(f"{B}/admin/teste-links", headers=adm, json={"perfil": "todos", "dias": 30, "creditos": 10, "mensagem": "Oi, teste o app!"})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    assert "aposentei" in url and "inss" not in url.lower() and "/api/web/t/" in url
    c = url.rsplit("/", 1)[1]
    rr = requests.get(f"{B}/web/t/{c}", allow_redirects=False)
    assert rr.status_code == 302 and rr.headers["location"].startswith("/api/web/teste/")
    d = run(db.teste_links.find_one({"curto": c}))
    assert d["mensagem"] == "Oi, teste o app!"
    run(db.teste_links.delete_one({"curto": c}))
