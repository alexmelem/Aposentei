# iter443 setup: demo case with 177 months (carência 177), only "parar" scenario, 3 TEST_ salaries below minimum (2021) -> complementação should "passa a ter direito".
# Restore with: python /app/backend/tests/snap_iter443_demo_plan.py restore
import os
import sys

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
Q = {'caso_id': 'cs_demo_escritorio', 'chave': 'o:of_demo_escritorio'}
mode = sys.argv[1] if len(sys.argv) > 1 else "passa"
per = db.casos_periodos.find_one(Q)
p1 = dict(per['periodos'][-1], pid='p2', inicio='2010-01-01', fim=os.environ.get('FIM', '2024-10-20'), tipo='comum', indice=1.0)
db.casos_periodos.update_one(Q, {'$set': {'periodos': [p1]}})
sal = db.casos_salarios.find_one(Q)
itens = [x for x in sal.get('itens') or [] if not str(x.get('sid', '')).startswith('TEST_')]
itens += [{"sid": f"TEST_c{i}", "competencia": f"{m:02d}/2021", "valor": 500.0, "origem": "manual"} for i, m in enumerate((3, 4, 5))]
db.casos_salarios.update_one(Q, {'$set': {'itens': itens}})
cens = [{"id": "parar", "nome": "TEST_ parar", "categoria": "parar", "salario": 0, "periodicidade": "mensal"}]
if mode == "chart":
    cens += [{"id": f"c{i}", "nome": f"TEST_ c{i}", "categoria": "individual", "salario": v, "periodicidade": "mensal"} for i, v in enumerate((1621, 3000, 5000, 7000, 8500))]
db.casos_planejamento.update_one(Q, {'$set': {'cenarios': cens, 'atraso': None}})
print('ok', mode, per.get('nascimento'), per.get('sexo'))
