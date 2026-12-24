"""Iter 453 adhoc: NF em foto (IA) e XML com prestador/tomador invertidos."""
import io, os, uuid, datetime, requests
from dotenv import load_dotenv
from pymongo import MongoClient
from PIL import Image, ImageDraw, ImageFont
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
tok = lambda e, p: {"Authorization": "Bearer " + requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()["session_token"]}
adm, cli = tok("equipe@inssfacil.com", "EquipeINSS2026"), tok("teste@inssfacil.com", "teste123")
code = "TESTIA" + uuid.uuid4().hex[:4].upper()
rids = []
try:
    assert requests.post(f"{B}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "TEST_IA", "parceiro_doc": "52998224725"}).status_code == 200
    agora = datetime.datetime.now(datetime.timezone.utc)
    for _ in range(2):
        rid = "rp_" + uuid.uuid4().hex[:12]; rids.append(rid)
        db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": agora.strftime("%Y-%m"), "valor": 45.3, "status": "aguardando_nf", "criado_em": agora})
    # swap: prestador = CNPJ do app, tomador = CPF do indicador
    x = (b"<CompNfse><Nfse><InfNfse><Servico><Valores><ValorServicos>45.30</ValorServicos></Valores></Servico>"
         b"<PrestadorServico><CpfCnpj><Cnpj>29242165000151</Cnpj></CpfCnpj></PrestadorServico><TomadorServico><CpfCnpj><Cpf>52998224725</Cpf></CpfCnpj></TomadorServico></InfNfse></Nfse></CompNfse>")
    r = requests.post(f"{B}/parceiro/repasses/{rids[0]}/nf", headers=cli, files={"file": ("nf.xml", x, "text/xml")})
    print("SWAP XML ->", r.status_code, r.json().get("status"), db.parceiro_repasses.find_one({"repasse_id": rids[0]})["conferencia"])
    img = Image.new("RGB", (900, 500), "white"); d = ImageDraw.Draw(img)
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    except Exception: f = ImageFont.load_default()
    for i, t in enumerate(["NOTA FISCAL DE SERVICOS ELETRONICA - NFS-e", "PRESTADOR: Joao Teste  CPF 529.982.247-25", "TOMADOR: Aposentei Ltda  CNPJ 29.242.165/0001-51", "VALOR TOTAL DOS SERVICOS: R$ 45,30"]):
        d.text((30, 40 + i * 90), t, fill="black", font=f)
    b = io.BytesIO(); img.save(b, "PNG")
    r = requests.post(f"{B}/parceiro/repasses/{rids[1]}/nf", headers=cli, files={"file": ("nf.png", b.getvalue(), "image/png")}, timeout=120)
    print("IA PNG ->", r.status_code, r.json().get("status"), db.parceiro_repasses.find_one({"repasse_id": rids[1]})["conferencia"])
finally:
    db.parceiro_repasses.delete_many({"repasse_id": {"$in": rids}})
    db.promo_codes.delete_one({"code": code})
    print("cleaned")
