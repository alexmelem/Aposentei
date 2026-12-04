# Iteração 117 (UI): espera o quiz de visitante criado pela UI (nascimento marcador) e põe current=resultado para testar o resgate
import sys, time
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["test_database"]
MARK = sys.argv[1] if len(sys.argv) > 1 else "10/05/1957"
t0 = datetime.now(timezone.utc) - timedelta(seconds=5)
for _ in range(240):
    q = db.quizzes.find_one({"user_id": None, "dados.nascimento": MARK, "created_at": {"$gt": t0}})
    if q:
        db.quizzes.update_one({"quiz_id": q["quiz_id"]}, {"$set": {"current": {"tipo": "resultado", "benefit_key": "auxilio_doenca", "benefit_name": "TEST_Auxilio UI",
                                                                               "explicacao": "TEST explicação UI", "documentos": [], "proximos_passos": []}}})
        open("/tmp/ui_quiz_ids", "a").write(q["quiz_id"] + "\n")
        print("planted", q["quiz_id"], flush=True)
        break
    time.sleep(0.5)
