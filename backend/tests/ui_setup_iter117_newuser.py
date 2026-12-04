# Iteração 117 (UI): novo usuário TEST_ pelo acesso por código. 1) põe resultado no quiz de visitante marcado; 2) planta código 123456 após a solicitação
import hashlib, os, sys, time
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
import acesso as ac  # noqa: E402

DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PEPPER = hashlib.sha256(f"acesso:{os.environ['JWT_SECRET']}".encode()).hexdigest()
EMAIL, MARK = sys.argv[1], sys.argv[2]
k = ac.chave_contato(PEPPER, EMAIL)
t0 = datetime.now(timezone.utc) - timedelta(seconds=5)
done_q = done_c = False
for _ in range(400):
    if not done_q:
        q = DB.quizzes.find_one({"user_id": None, "dados.nascimento": MARK, "created_at": {"$gt": t0}})
        if q:
            DB.quizzes.update_one({"quiz_id": q["quiz_id"]}, {"$set": {"current": {"tipo": "resultado", "benefit_key": "auxilio_doenca", "benefit_name": "TEST_Auxilio Novo",
                                                                                   "explicacao": "TEST explicação novo", "documentos": [], "proximos_passos": []}}})
            print("quiz", q["quiz_id"], flush=True); done_q = True
    if not done_c and DB.acesso_codigos.find_one({"ck": k, "criado": {"$gt": t0}, "sal": {"$ne": "s1"}}):
        t = datetime.now(timezone.utc)
        DB.acesso_codigos.update_many({"ck": k, "usado": False}, {"$set": {"usado": True}})
        DB.acesso_codigos.insert_one({"ck": k, "tipo": "email", "sal": "s1", "resumo": ac.resumo(PEPPER, "s1", EMAIL, "123456"), "tentativas": 0,
                                      "usado": False, "cancelado": False, "criado": t, "expira": t + timedelta(minutes=10)})
        print("code planted", flush=True); done_c = True
    if done_q and done_c:
        break
    time.sleep(0.5)
