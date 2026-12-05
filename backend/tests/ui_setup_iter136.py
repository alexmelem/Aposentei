"""UI setup iter136 (depois de ui_setup_iter134 setup + test_iter136): limpa as exigências do recurso do cliente (TEST_) e planta,
no escritório TEST_, uma peça de recurso validada e um consumo de recurso-negativa nas últimas 24 h. `cleanup` remove só o plantado aqui."""
import json, os, sys, uuid
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import DB
S = json.load(open("/tmp/it133_ui.json"))
cmd = (sys.argv[1:] or ["setup"])[0]
if cmd == "setup":
    DB.pecas.update_one({"peca_id": S["peca_id"]}, {"$unset": {"exigencias": ""}})
    base = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0})
    pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"
    DB.pecas.insert_one({**base, "peca_id": pid, "user_id": S["o_uid"], "office_id": S["office_id"], "case_id": S["case_id"], "validada": True})
    cid = f"TEST_cons_{uuid.uuid4().hex[:8]}"
    try:
        DB.consumos.insert_one({"consumo_id": cid, "office_id": S["office_id"], "servico": "recurso-negativa", "status": "debitado", "creditos": 0, "at": datetime.now(timezone.utc)})
    except Exception as e:
        print("consumo nao plantado:", e)
    S.update({"o_peca": pid, "cons": cid})
    json.dump(S, open("/tmp/it133_ui.json", "w"), indent=1)
    print(pid, cid)
else:
    DB.pecas.delete_one({"peca_id": S.get("o_peca")})
    DB.consumos.delete_one({"consumo_id": S.get("cons")})
    print("cleanup136 ok")
