"""Iter320 UI: cenário 'já cumpre' com 2 vínculos nos últimos 3 meses + pedido pago de restituicao-teto. Uso: python adhoc_iter320_ui_cenario.py [limpar]"""
import json
import os
import sys
from datetime import date

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
cfg = json.load(open('/tmp/ui317.json'))
uid = cfg["user_id"]
if "limpar" in sys.argv:
    print("pedido:", db.servico_pedidos.delete_many({"user_id": uid, "nome": "TEST_iter320_ui"}).deleted_count)
    sys.exit()
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {cfg['token']}"})
h = date.today()
ms = [((h.year * 12 + h.month - 1 - k) // 12, (h.year * 12 + h.month - 1 - k) % 12 + 1) for k in (4, 3, 2)]
de, ate = f"{ms[0][1]:02d}/{ms[0][0]}", f"{ms[2][1]:02d}/{ms[2][0]}"
fim = f"{ms[2][0]}-{ms[2][1]:02d}-28"
per = [{"pid": "p1", "inicio": "1985-01-01", "fim": fim, "empresa": "TEST_Alfa"}, {"pid": "p2", "inicio": f"{ms[0][0]}-{ms[0][1]:02d}-01", "fim": fim, "empresa": "TEST_Beta"}]
print(s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": "1958-03-01", "periodos": per}).status_code)
print(s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}).status_code)
for lo in ({"de": "07/1994", "ate": ate, "valor": 7000, "empresa": "TEST_Alfa", "vinculo": "p1"}, {"de": de, "ate": ate, "valor": 3000, "empresa": "TEST_Beta", "vinculo": "p2"}):
    print(s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, **lo}).status_code)
print(s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}).status_code)
md = s.get(f"{U}/salarios").json()["beneficios"]["melhor_data"]
print({k: v for k, v in md.items() if k != "serie"})
if not db.servico_pedidos.find_one({"user_id": uid, "slug": "restituicao-teto", "nome": "TEST_iter320_ui"}):
    db.servico_pedidos.insert_one({"user_id": uid, "slug": "restituicao-teto", "status": "pago", "nome": "TEST_iter320_ui"})
j = s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "meu-caso"}).json()
print("linhas:", [(x["competencia"], x.get("vinculo")) for x in j.get("linhas", [])])
