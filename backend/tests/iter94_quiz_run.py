# Iteration 94: roda o quiz real (LLM) com um usuário TEST_ até o resultado e salva o step em /tmp/iter94_quiz.json; "clean" remove por id.
import json, sys, uuid, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
OUT = "/tmp/iter94_quiz.json"

if sys.argv[1] == "run":
    tag = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST94 Quiz {tag}", "email": f"test_iter94q_{tag}@example.com", "phone": "91988880000", "password": "TEST_senha94", "accept_terms": True}, timeout=30)
    uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    s = requests.post(f"{B}/ai/quiz/start", headers=h, timeout=120).json()
    qid, step, log = s["quiz_id"], s["step"], []
    for i in range(14):
        log.append(step)
        print(i, step.get("tipo"), (step.get("texto") or "")[:140], flush=True)
        if step.get("tipo") == "resultado":
            break
        t = (step.get("texto") or "").lower()
        if step.get("tipo") == "foto":
            ans = "pular_foto"
        elif step.get("tipo") == "deficiencia":
            ans = "física (perdi parte da perna em 2005)"
        elif step.get("tipo") == "atrasados":
            ans = "nao_sei"
        elif any(w in t for w in ("nunca", "recebe algum", "já recebe", "pensão", "grávida", "morreu", "falec", "acidente", "doença", "rural", "roça", "professor", "insalub")):
            ans = "nao"
        else:
            ans = "sim"
        print("   ->", ans, flush=True)
        step = requests.post(f"{B}/ai/quiz/{qid}/answer", headers=h, json={"answer": ans}, timeout=120).json().get("step") or {}
    json.dump({"uid": uid, "tok": tok, "quiz_id": qid, "result": step}, open(OUT, "w"), ensure_ascii=False)
    print(json.dumps(step, ensure_ascii=False)[:1500])
else:
    s = json.load(open(OUT))
    for col in ("quizzes", "triages", "consents", "notifications", "user_sessions", "documents"):
        db[col].delete_many({"user_id": s["uid"]})
    db.users.delete_one({"user_id": s["uid"]})
    print("cleaned", s["uid"])
