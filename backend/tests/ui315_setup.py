"""Setup/cleanup p/ UI iter315: token do dono + caso TEST_ com salários 4321 (python ui315_setup.py [limpar])."""
import json, os, sys, uuid
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
BASE = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + '/api'
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
if len(sys.argv) > 1:
    c = json.load(open('/tmp/ui315.json'))['caso']
    db.office_cases.delete_one({'case_id': c}); db.casos_salarios.delete_many({'caso_id': c}); db.casos_periodos.delete_many({'caso_id': c})
    print('limpo', c); sys.exit()
tok = requests.post(f'{BASE}/auth/login', json={'email': 'test_owner_desat@exemplo.com', 'password': 'Teste123!'}).json(); tok = tok.get('token') or tok['session_token']
u = db.users.find_one({'email': 'test_owner_desat@exemplo.com'}); m = db.office_members.find_one({'user_id': u['user_id'], 'status': 'ativo'})
caso = f'TEST_c315ui_{uuid.uuid4().hex[:6]}'
db.office_cases.insert_one({'case_id': caso, 'office_id': m['office_id'], 'title': 'TEST_ caso UI 315', 'client_id': 'TEST_cli315', 'created_at': __import__('datetime').datetime.now(__import__('datetime').timezone.utc)})
h = {'Authorization': f'Bearer {tok}'}
r = requests.put(f'{BASE}/casos/{caso}/salarios', headers=h, json={'itens': [{'sid': 'a1', 'competencia': '01/2025', 'valor': 4321, 'empresa': 'TEST_Cli'}], 'regra': 'ec103'})
print(r.status_code, requests.post(f'{BASE}/motores/requerimento-beneficio/sugerir', headers=h, json={'dados': {}, 'caso_id': 'meu-caso'}).json())
json.dump({'token': tok, 'caso': caso}, open('/tmp/ui315.json', 'w')); print(caso)
