import os,json,sys;from dotenv import load_dotenv;load_dotenv('/app/backend/.env');from pymongo import MongoClient
db=MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']];D=json.load(open('/tmp/iter384.json'))
s=db.motor_resultados.find_one({"slug":"conferencia-retencao"},{"_id":0}) or db.motor_resultados.find_one({}, {"_id":0})
print(sorted(s.keys()), s.get("slug"))
s.update({"rid":"TEST_i384rid","office_id":D['contabil']['office_id'],"case_id":D['contabil']['cases'][0],"user_id":D['contabil']['user_id']})
db.motor_resultados.delete_many({"rid":"TEST_i384rid"}); db.motor_resultados.insert_one(s); print("planted")
