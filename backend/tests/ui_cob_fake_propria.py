# Planta/remove conta Asaas própria FALSA (sandbox, chave 'fake') no escritório TEST_ do iter336, para testar a UI de cobranças.
import json, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import server as S  # noqa: E402
from pymongo import MongoClient  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
oid = json.load(open("/tmp/iter336.json"))["owner"]["office_id"]
if sys.argv[1] == "plant":
    nonce = os.urandom(12)
    enc = nonce + S._fin_aes().encrypt(nonce, b"fake", oid.encode())
    db.offices.update_one({"office_id": oid, "name": {"$regex": "^TEST_i336"}}, {"$set": {"fin_asaas": {"enc": enc, "ambiente": "sandbox"}}})
    print("planted", oid)
else:
    db.offices.update_one({"office_id": oid}, {"$unset": {"fin_asaas": ""}})
    print("removed", oid, db.baas_transacoes.count_documents({"office_id": oid}), db.gestao_lanc.count_documents({"office_id": oid, "origem": "cobranca"}))
