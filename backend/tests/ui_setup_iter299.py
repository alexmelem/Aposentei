"""Iter299 UI: planta (setup) ou apaga (cleanup) 1 nota NFS-e autorizada TEST_ no espaço do dono de teste (test_owner_desat) para abrir
NfEventoFolha (nf-cancelar / nf-substituir). Também apaga os compromissos TEST_ da agenda criados pela UI, pelo ag_id. Uso: python ui_setup_iter299.py setup|cleanup"""
import json
import os
import sys
import uuid
import datetime as dt

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OUT = "/tmp/ui299.json"
OID = "of_a9afc3c07a08"
if sys.argv[1] == "setup":
    nid = f"nf_TEST_{uuid.uuid4().hex[:10]}"
    db.nfse_notas.insert_one({"nf_id": nid, "office_id": OID, "referencia": nid, "cnpj": "11222333000181", "status": "autorizada", "acbr_id": "TEST_acbr_fake",
                              "chave_nfse": "TEST" + "1" * 46, "valor": 250.0, "descricao": "TEST_ Consultoria previdenciaria", "tomador_nome": "TEST_ Tomador UI",
                              "tomador_doc": "52998224725", "numero": "999", "numero_dps": 999, "criado_em": dt.datetime.now(dt.timezone.utc)})
    json.dump({"nf_id": nid}, open(OUT, "w"))
    print(nid)
else:
    d = json.load(open(OUT))
    print("nota", db.nfse_notas.delete_one({"nf_id": d["nf_id"], "office_id": OID}).deleted_count)
    for ag in d.get("agenda", []):
        print("agenda", ag, db.office_agenda.delete_one({"ag_id": ag, "office_id": OID}).deleted_count)
