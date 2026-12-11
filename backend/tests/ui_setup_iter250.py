"""Iter250 UI setup: reaproveita ui_setup_iter249 (usuário TEST_ com relatorio-caso-especial e simulacao-beneficio pagos) e planta
um tempo_especial pronto + uma conferência pronta com critérios (sem IA). Uso: setup|cleanup."""
import json, os, subprocess, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient
sys.path.insert(0, "/app/backend")
import criterios as crit  # noqa: E402
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui249.json")
S = "/app/backend/tests/ui_setup_iter249.py"
if sys.argv[1] == "setup":
    print(subprocess.check_output([sys.executable, S, "setup"]).decode().strip())
    d = json.loads(F.read_text())
    n = datetime.now(timezone.utc)
    resp = [{"id": "cnis_carencia", "resposta": "TEST_ Sim, 300 contribuições", "favoravel": True, "base_legal": "art. 25, II, Lei 8.213/91"},
            {"id": "ppp_epi", "resposta": "TEST_ EPI informado eficaz, mas o agente é ruído", "favoravel": False}]
    crs = crit.normalizar(crit.lista({"cnis", "ppp"}, "tempo_especial"), resp)
    if "--sem-te" not in sys.argv:
        db.tempo_especial.insert_one({"te_id": "TEST_te250_" + uuid.uuid4().hex[:6], "user_id": d["uid"], "office_id": None, "status": "pronto", "created_at": n,
                                      "documentos": {"cnis": 1, "ppp": 1}, "resultado": {"conclusao": {"possibilidade": "Possível", "fundamento": "TEST_"}, "cumpridos": 1,
                                      "nao_cumpridos": 0, "itens": [{"requisito": "TEST_ req", "documento": "PPP", "base_legal": "", "situacao": "Cumprido"}], "criterios": crs, "aviso": "TEST_"}})
    cid = "TEST_conf250_" + uuid.uuid4().hex[:6]
    db.conferences.insert_one({"conf_id": cid, "user_id": d["uid"], "status": "pronto", "created_at": n,
                               "result": {"beneficio": "TEST_ Aposentadoria", "itens": [{"titulo": "TEST_ item", "status": "ok", "detalhe": "x"}],
                                          "criterios": crit.normalizar(crit.lista({"cnis"}, "conferencia"), resp)}})
    d["conf"] = cid
    F.write_text(json.dumps(d))
else:
    d = json.loads(F.read_text())
    if d.get("conf"):
        db.conferences.delete_one({"conf_id": d["conf"]})
    print(subprocess.check_output([sys.executable, S, "cleanup"]).decode().strip())
