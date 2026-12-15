"""Iter290 UI: semeia (setup) ou apaga (cleanup) cliente TEST_ (escritorio e contabil) e emitente TEST_ (contabil). Uso: python ui_seed_iter290.py setup|cleanup"""
import json
import os
import sys

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CFG = json.load(open("/tmp/ui286.json"))
CL = {"escritorio": "TEST_ui290_cle", "contabil": "TEST_ui290_clc"}
CNPJ = "11222333000181"


def setup():
    for k, cid in CL.items():
        db.office_clients.update_one({"client_id": cid}, {"$set": {"office_id": CFG[k]["oid"], "client_id": cid, "name": "TEST_ UI Pedido", "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc), "cpf": "52998224725", "email": "delivered@resend.dev",
                                                                   "whatsapp": "11988887777", "deleted_at": None, "endereco": {"logradouro": "Rua A", "numero": "10", "bairro": "Centro", "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"}}}, upsert=True)
    db.nfse_emitentes.update_one({"office_id": CFG["contabil"]["oid"], "cnpj": CNPJ}, {"$set": {"nome": "TEST_ Emit UI", "regime": "simples", "uf": "SP", "codigo_municipio": "3550308", "logradouro": "Rua B",
                                                                                              "numero": "1", "bairro": "Centro", "cep": "01001000", "removido_em": None}}, upsert=True)
    print("ok", CL)


def cleanup():
    oids = [CFG[k]["oid"] for k in CL]
    for c in ("doc_pedidos", "office_client_docs", "office_clients"):
        db[c].delete_many({"client_id": {"$in": list(CL.values())}, "office_id": {"$in": oids}})
    db.nfse_emitentes.delete_many({"office_id": CFG["contabil"]["oid"], "cnpj": CNPJ})
    print("cleanup ok")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
