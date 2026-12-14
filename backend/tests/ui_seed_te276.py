# Iter276: semeia uma análise de tempo especial pronta (com parecer) para o usuário TEST_ do ui_setup_iter276 (removida no cleanup via te_id).
import json, os, uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/backend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
d = json.load(open("/tmp/ui276.json")); te = "TEST_te_" + uuid.uuid4().hex[:8]
db.tempo_especial.insert_one({"te_id": te, "user_id": d["uid"], "office_id": None, "status": "pronto", "created_at": datetime.now(timezone.utc),
  "resultado": {"segurado": "TEST_ It274", "em": "14/12/2026", "cumpridos": 1, "conclusao": "TEST conclusão", "aviso": "TEST aviso",
    "itens": [{"requisito": "TEST PPP assinado", "situacao": "Cumprido", "detalhe": "TEST"}, {"requisito": "TEST LTCAT", "situacao": "Não cumprido", "detalhe": "TEST"}],
    "periodos": [{"inicio": "01/01/1990", "fim": "30/06/2005", "empresa": "TEST Metalurgica Alfa", "situacao": "Especial", "agente": "Ruído 92 dB"}],
    "parecer": {"tipo": "favoravel", "ementa": "TEST ementa", "relatorio": "TEST relatório", "fundamentacao": ["TEST fund"], "conclusao": "TEST conc", "ressalvas": ["TEST ressalva"], "aviso": "TEST"}}})
d["te_id"] = te; json.dump(d, open("/tmp/ui276.json", "w")); print("te", te)
