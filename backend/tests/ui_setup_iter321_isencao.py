"""Iter321 UI: sobe laudo + 5 informes + 1 declaração e um pedido pago de isenção IR para o consumidor TEST_ de /tmp/iter321.json.
Uso: python ui_setup_iter321_isencao.py | python ui_setup_iter321_isencao.py limpar"""
import json
import os
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(__file__))
from test_iter321_painel_carta_enviar_isencao import INF, _pdf  # noqa: E402

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "isencao-ir-doenca-grave"
CF, OUT = "/tmp/iter321.json", "/tmp/iter321_docs.json"
u = json.load(open(CF))

if "limpar" in sys.argv:
    d = json.load(open(OUT))
    print("docs:", db.documents.delete_many({"user_id": u["user_id"], "doc_id": {"$in": d["docs"]}}).deleted_count)
    print("pedido:", db.servico_pedidos.delete_one({"user_id": u["user_id"], "slug": SLUG, "nome": "TEST_iter321_ui"}).deleted_count)
    for c in ("motor_autos", "motor_resultados", "consultas", "motor_leituras", "audit_log", "ilim_pf_usos"):
        db[c].delete_many({"user_id": u["user_id"]})
    sys.exit()

h = {"Authorization": f"Bearer {u['token']}"}
db.servico_pedidos.insert_one({"user_id": u["user_id"], "slug": SLUG, "status": "pago", "nome": "TEST_iter321_ui"})
ids = {}


def up(kind, nome, txt):
    r = requests.post(f"{BASE}/api/upload", files={"file": (nome, _pdf(txt), "application/pdf")}, data={"kind": kind}, headers=h, timeout=60)
    r.raise_for_status()
    ids[nome] = r.json()["doc_id"]


up("laudo", "TEST_laudo.pdf", "LAUDO MEDICO PERICIAL\nPaciente: TEST_ Salarios Iter317\nDiagnostico: neoplasia maligna (CID C50) em 10/03/2022\nData do laudo: 15/04/2022")
for a in range(2020, 2025):
    up("informe_rendimentos", f"TEST_informe_{a}.pdf", INF.format(a=a, r="48.000,00", i=f"3.{a - 2000}0,00"))
up("declaracao_ir", "TEST_declaracao_2024.pdf", "DECLARACAO DE AJUSTE ANUAL - EXERCICIO 2025 ANO-CALENDARIO 2024\nRendimentos tributaveis: R$ 50.000,00")
json.dump({"docs": list(ids.values()), "ids": ids}, open(OUT, "w"))
print(json.dumps(ids))
