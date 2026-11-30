# Iteration 98: checklist "ready" for client WITHOUT contract (plans closed) once everything is delivered
import os
import sys
import uuid
import asyncio
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)
os.chdir("/app/backend")
import server  # noqa: E402


def run(c):
    return LOOP.run_until_complete(c)


def test_checklist_ready_without_contract():
    email = f"test_chkready_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_Chk Pronto",
                                                        "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    tok, uid = r.json()["session_token"], r.json()["user"]["user_id"]
    h = {"Authorization": f"Bearer {tok}"}
    try:
        requests.post(f"{BASE_URL}/api/triage", headers=h, json={"tem_doenca_ou_acidente": True, "tem_laudo_medico": True, "trabalhou_com_carteira": False, "idade": 40, "sexo": "F"}, timeout=30)
        requests.put(f"{BASE_URL}/api/profile", headers=h, json={"whatsapp": "11987654321", "cep": "01001000", "logradouro": "Praca da Se", "numero": "1",
                                                                 "bairro": "Se", "cidade": "Sao Paulo", "uf": "SP", "cpf": "52998224725"}, timeout=30)
        async def seed():
            for k in ("rg", "cpf", "comprovante", "laudo", "cnis", "ctps", "atestado", "exame", "receita"):
                await server.db.documents.insert_one({"doc_id": f"TEST_doc_{uuid.uuid4().hex[:6]}", "user_id": uid, "kind": k, "filename": f"TEST_{k}.jpg",
                                                      "storage_path": "x", "size": 1, "content_type": "image/jpeg", "created_at": server.now_utc()})
        run(seed())
        d = requests.get(f"{BASE_URL}/api/checklist", headers=h, timeout=30).json()
        for i in d["items"]:
            print(i["key"], i["done"], i["text"][:80])
        print("ready:", d["ready"])
        not_done = [i["key"] for i in d["items"] if not i["done"]]
        assert not_done in ([], ["gov"], ["assinar"], ["gov", "assinar"]), not_done
        assert "assinar" not in not_done, "'assinar' item can never be done without a contract (legal docs only generated with adhesion) -> ready never true"
    finally:
        async def clean():
            for name in await server.db.list_collection_names():
                if not name.startswith("system."):
                    await server.db[name].delete_many({"user_id": uid})
        run(clean())
