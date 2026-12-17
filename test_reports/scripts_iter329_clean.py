# Iter329: apaga planejamento/BPC dos casos TEST_ (por chave dos usuários/escritórios criados), depois rode setup_iter327.py clean
import json, os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
d = json.load(open("/tmp/ui_iter327.json"))
ch = [f"u:{v['user_id']}" for v in d.values()] + [f"o:{d[k]['office_id']}" for k in ("esc", "cont")]
for c in ("casos_planejamento", "casos_bpc", "casos_salarios", "casos_periodos"):
    print(c, db[c].delete_many({"chave": {"$in": ch}}).deleted_count)
