"""Iter409 helper: set/restore perfil_inicial of teste@inssfacil.com, snapshot/cleanup notifications created during run, backdate ponto lock.
Uso: python tests/iter409_helper.py start | ponto_reset | status | end"""
import json, os, sys
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
EMAIL = "teste@inssfacil.com"
SNAP = "/tmp/iter409_notif.json"


def uid():
    return db.users.find_one({"email": EMAIL}, {"user_id": 1})["user_id"]


def start():
    u = uid()
    ids = [str(n["_id"]) for n in db.notifications.find({"user_id": u}, {"_id": 1})]
    json.dump(ids, open(SNAP, "w"))
    db.users.update_one({"email": EMAIL}, {"$set": {"perfil_inicial": "funcionario"}})
    print("start ok; notifs before:", len(ids), "perfil:", db.users.find_one({"email": EMAIL}, {"perfil_inicial": 1})["perfil_inicial"])


def ponto_reset():
    db.folha_funcionarios.update_one({"func_id": "TEST_ponto_f1"}, {"$set": {"ponto_ult": datetime.now(timezone.utc) - timedelta(minutes=5)}})
    db.folha_empresas.update_one({"empresa_id": "TEST_ponto_emp"}, {"$set": {"ponto.selfie_obrigatoria": False}})
    print("batidas:", db.ponto_batidas.count_documents({"empresa_id": "TEST_ponto_emp"}))


def status():
    print("batidas:", db.ponto_batidas.count_documents({"empresa_id": "TEST_ponto_emp"}))
    for b in db.ponto_batidas.find({"empresa_id": "TEST_ponto_emp"}, {"_id": 0, "nsr": 1, "hora": 1, "tipo": 1, "sem_local": 1}):
        print(b)


def end():
    u = uid()
    before = set(json.load(open(SNAP))) if os.path.exists(SNAP) else None
    db.users.update_one({"email": EMAIL}, {"$set": {"perfil_inicial": "anterior"}})
    deleted = 0
    if before is not None:
        for n in db.notifications.find({"user_id": u}, {"_id": 1}):
            if str(n["_id"]) not in before:
                db.notifications.delete_one({"_id": n["_id"]}); deleted += 1
    print("restored perfil:", db.users.find_one({"email": EMAIL}, {"perfil_inicial": 1})["perfil_inicial"], "notifs deleted:", deleted)


{"start": start, "ponto_reset": ponto_reset, "status": status, "end": end}[sys.argv[1]]()
