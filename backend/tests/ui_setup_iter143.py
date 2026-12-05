"""UI setup iter143: cliente TEST_ (CPF+PIN 4321) com recurso-negativa pago e CNIS/carta para a montagem em segundo plano.
Uso: python ui_setup_iter143.py setup | cleanup. Grava /tmp/it143_ui.json."""
import json, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, "/app/backend/tests")
from test_iter143_limpeza_jobs import BASE, DB, _cpf

F = "/tmp/it143_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]
if cmd == "cleanup":
    o = json.load(open(F))
    for uid in o["users"]:
        for col in ("pecas", "peca_jobs", "documents", "servico_pedidos", "user_sessions", "peca_questionarios", "conferencias_motor"):
            DB[col].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok", o["users"])
    sys.exit(0)
cpf = _cpf()
r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_Iter143 Peca", "pin": "4321", "aceite": True}, timeout=30)
r.raise_for_status()
uid = DB.users.find_one({"cpf": cpf})["user_id"]
agora = datetime.now(timezone.utc)
DB.users.update_one({"user_id": uid}, {"$set": {"phone": "11987654321", "aviso_privado_aceito_em": agora}})
DB.servico_pedidos.insert_one({"pedido_id": f"TEST_sp_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": agora})
for k in ("cnis", "carta_inss"):
    DB.documents.insert_one({"doc_id": f"TEST_doc_{uuid.uuid4().hex[:8]}", "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "storage_path": f"TEST_{k}.pdf", "size": 10, "content_type": "application/pdf", "deleted_at": None, "created_at": agora})
extra = sys.argv[2:] or []
json.dump({"cpf": cpf, "uid": uid, "users": [uid] + extra}, open(F, "w"))
print(json.dumps({"cpf": cpf, "uid": uid}))
