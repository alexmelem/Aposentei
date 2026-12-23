# iter443: snapshot/restore of the demo plan, salaries and periods (cs_demo_escritorio) — `save` | `restore` | `show`
import asyncio
import os
import pickle
import sys

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv('/app/backend/.env')
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
Q = {'caso_id': 'cs_demo_escritorio', 'chave': 'o:of_demo_escritorio'}
F = '/tmp/iter443_snap.pkl'
COLS = ('casos_planejamento', 'casos_salarios', 'casos_periodos')


async def main(mode):
    if mode == 'save':
        d = {c: await db[c].find_one(Q) for c in COLS}
        pickle.dump(d, open(F, 'wb'))
        print('saved', {c: bool(v) for c, v in d.items()})
    elif mode == 'restore':
        d = pickle.load(open(F, 'rb'))
        for c, v in d.items():
            if v:
                await db[c].replace_one({'_id': v['_id']}, v)
            else:
                await db[c].delete_one(Q)
        print('restored')
    else:
        p = await db.casos_periodos.find_one(Q, {'_id': 0})
        print('periodos', [(x.get('inicio'), x.get('fim')) for x in p.get('periodos') or []])
        pl = await db.casos_planejamento.find_one(Q, {'_id': 0})
        print('plan keys', list((pl or {}).keys()))


asyncio.run(main(sys.argv[1]))
