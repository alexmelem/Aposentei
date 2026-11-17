# Iteration 27 UI seed: TEST_ user with accepted adhesion + auxilio_doenca triage (extras in /fill-data). Writes CTPS/RG images to /tmp. Prints JSON.
import io, os, json, uuid, requests
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient
from PIL import Image, ImageDraw, ImageFont

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
email = f"test_iter27ui_{uuid.uuid4().hex[:6]}@example.com"
d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter27 UI"}).json()
uid = d["user"]["user_id"]
DB.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uuid.uuid4().hex[:8]}", "user_id": uid, "with_lawyer": False, "plan": "guiado",
                         "price": 1621.0, "installments": 12, "accepted": True, "accepted_at": datetime.now(timezone.utc) - timedelta(days=1)})
DB.triages.insert_one({"triage_id": f"TEST_tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": "auxilio_doenca",
                       "created_at": datetime.now(timezone.utc)})
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34) if os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") else ImageFont.load_default()


def img(path, lines):
    im = Image.new("RGB", (1000, 140 + 60 * len(lines)), "white"); dr = ImageDraw.Draw(im)
    for i, t in enumerate(lines):
        dr.text((40, 40 + 60 * i), t, fill="black", font=font)
    im.save(path, "JPEG", quality=90)

img("/tmp/iter27_ctps.jpg", ["CARTEIRA DE TRABALHO E PREVIDENCIA SOCIAL", "CONTRATO DE TRABALHO", "Empregador: TEST INDUSTRIA LTDA", "Cargo: AUXILIAR DE PRODUCAO", "Data admissao: 03/02/2020"])
img("/tmp/iter27_rg.jpg", ["CARTEIRA DE IDENTIDADE - REGISTRO GERAL", "Nome: JOANA TESTE DA SILVA", "RG: 12.345.678-9", "CPF: 529.982.247-25", "Nascimento: 10/05/1960"])
print(json.dumps({"email": email, "uid": uid}))
