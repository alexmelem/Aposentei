# Iter 86: apaga do Drive do app os arquivos/pasta do cliente TEST de /tmp/ui78.json (por id) e os pedidos de documento dele. Rodar antes do ui_setup_iter78.py cleanup
import asyncio, json, sys
sys.path.insert(0, "/app/backend")
import server  # noqa
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
d = json.load(open("/tmp/ui78.json"))
u = db.users.find_one({"user_id": d["uid"]}, {"_id": 0}) or {}


async def main():
    mode, _ = await server._drive_mode()
    if not mode:
        return print("drive off")
    svc = server._sa_drive_service(server._sa_info()) if mode == "service_account" else server._drive_service((await server._google_settings())["refresh_token"])
    ids = [x["drive_file_id"] for x in db.documents.find({"user_id": d["uid"], "drive_file_id": {"$ne": None}}, {"drive_file_id": 1})]
    ids += [x["file_id"] for x in db.drive_analyses.find({"user_id": d["uid"], "file_id": {"$ne": None}}, {"file_id": 1})]
    ids += [u[k] for k in ("drive_folder_oauth", "drive_folder_service_account") if u.get(k)]
    for i in ids:
        try:
            svc.files().delete(fileId=i, supportsAllDrives=True).execute()
            print("drive deleted", i)
        except Exception as e:
            print("drive skip", i, str(e)[:80])

asyncio.new_event_loop().run_until_complete(main())
print(db.legal_doc_requests.delete_many({"user_id": d["uid"]}).deleted_count, db.drive_analyses.delete_many({"user_id": d["uid"]}).deleted_count)
