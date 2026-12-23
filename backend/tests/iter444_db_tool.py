# iter444: inspect / cleanup for "Aviso de Lei" (casos_planejamento lei_avisada_em/lei_motivo, plan_avisos_lei, notifications) — `show` | `clean <motivo_prefix_exact...>`
import asyncio
import os
import sys

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv('/app/backend/.env')
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


async def main(mode, args):
    if mode == 'show':
        ps = await db.casos_planejamento.find({}, {'_id': 0, 'chave': 1, 'caso_id': 1, 'por': 1, 'lei_motivo': 1, 'lei_avisada_em': 1}).to_list(1000)
        print('casos_planejamento', len(ps))
        for p in ps:
            u = await db.users.find_one({'user_id': p.get('por')}, {'_id': 0, 'email': 1}) if p.get('por') else None
            print(' ', p.get('chave'), p.get('caso_id'), p.get('por'), (u or {}).get('email'), p.get('lei_motivo'))
        print('plan_avisos_lei', await db.plan_avisos_lei.find({}, {'_id': 0}).to_list(50))
        cols = await db.list_collection_names()
        print('notif cols', [c for c in cols if 'notif' in c])
    elif mode == 'clean':
        motivos = args
        for m in motivos:
            r1 = await db.plan_avisos_lei.delete_many({'motivo': m})
            r2 = await db.casos_planejamento.update_many({'lei_motivo': m}, {'$unset': {'lei_avisada_em': '', 'lei_motivo': ''}})
            r3 = await db.notifications.delete_many({'title': 'Refazer o planejamento', 'body': {'$regex': 'A lei mudou \\(' + __import__('re').escape(m[:160])}})
            print(m, 'avisos', r1.deleted_count, 'planos', r2.modified_count, 'notifs', r3.deleted_count)


asyncio.run(main(sys.argv[1], sys.argv[2:]))
