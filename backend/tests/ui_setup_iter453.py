"""Iter 453 UI setup: python ui_setup_iter453.py setup|clean (estado em /tmp/iter453.json)."""
import json, os, sys, uuid, datetime, requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/iter453.json"
tok = lambda e, p: requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()["session_token"]
X = lambda v: (f"<CompNfse><Nfse><InfNfse><Servico><Valores><ValorServicos>{v}</ValorServicos></Valores></Servico><PrestadorServico><CpfCnpj><Cpf>52998224725</Cpf></CpfCnpj></PrestadorServico>"
               f"<TomadorServico><CpfCnpj><Cnpj>29242165000151</Cnpj></CpfCnpj></TomadorServico></InfNfse></Nfse></CompNfse>").encode()

if sys.argv[1] == "setup":
    adm, cli = tok("equipe@inssfacil.com", "EquipeINSS2026"), tok("teste@inssfacil.com", "teste123")
    H, C = {"Authorization": f"Bearer {adm}"}, {"Authorization": f"Bearer {cli}"}
    code = "TESTUI" + uuid.uuid4().hex[:4].upper()
    assert requests.post(f"{B}/admin/promo-codes", headers=H, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "TEST_UI Indicador"}).status_code == 200
    agora = datetime.datetime.now(datetime.timezone.utc)
    rids = []
    for _ in range(3):
        rid = "rp_" + uuid.uuid4().hex[:12]; rids.append(rid)
        db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": agora.strftime("%Y-%m"), "valor": 20.0, "status": "aguardando_nf", "criado_em": agora})
    for rid in rids:
        print(requests.post(f"{B}/parceiro/repasses/{rid}/nf", headers=C, files={"file": ("nf.xml", X("99.00"), "text/xml")}).json()["status"])
    print(requests.post(f"{B}/admin/parceiros/repasses/{rids[2]}/recusar", headers=H, json={"motivo": "TEST motivo recusa"}).json()["status"])
    pid = "pay_TEST_" + uuid.uuid4().hex[:8]
    db.rateios.insert_one({"payment_id": pid, "code": code, "valor": 999.0, "bruto": 9990.0, "em": agora, "status": "aguardando_nf", "repasse_id": "x"})
    json.dump({"adm": adm, "cli": cli, "code": code, "rids": rids, "pid": pid}, open(ST, "w"))
    print(json.dumps({"code": code, "rids": rids}))
else:
    s = json.load(open(ST))
    db.rateios.delete_many({"code": s["code"]})
    db.parceiro_repasses.delete_many({"repasse_id": {"$in": s["rids"]}})
    db.promo_codes.delete_one({"code": s["code"]})
    db.config.update_one({"_id": "repasses"}, {"$set": {"tomador_cnpj": "29242165000151"}})
    print("cleaned", s["code"])
