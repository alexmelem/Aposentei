"""UI setup iter126: dono de escritório com convite para conta nova (sem perfil), contador (espaço contábil) e consumidor novo.
`cleanup` apaga só pelos ids gravados em /tmp/it126_setup.json."""
import json, os, sys, uuid
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it126_setup.json"


def signup(tag, email=None):
    email = email or f"test_it126_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    return email, r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(ARQ))
    for oid in d["offices"]:
        DB.office_clients.delete_many({"office_id": oid})
        DB.office_members.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for uid in d["users"]:
        DB.registros_declarados.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.acesso_sessoes.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("removidos", len(d["users"]), "users", len(d["offices"]), "offices")
else:
    out = {"users": [], "offices": [], "accounts": {}, "tokens": {}}
    # dono de escritório
    email, uid, h = signup("dono")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Escritorio 126", "registro": {"tipo": "OAB", "numero": "123456", "uf": "SP", "aceite": True}}, headers=h, timeout=30)
    r.raise_for_status(); out["offices"].append(r.json()["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    out["accounts"]["dono"] = email
    # convidados (conta nova sem perfil) — um para o link, outro para o código
    for tag in ("conv", "codigo"):
        em = f"test_it126_{tag}_{uuid.uuid4().hex[:6]}@example.com"
        tok = requests.post(f"{BASE}/office/invites", json={"email": em, "role": "apoio"}, headers=h, timeout=30).json()["invite_token"]
        _, uid2, h2 = signup(tag, em)
        out["users"].append(uid2)
        requests.post(f"{BASE}/me/private-ack", headers=h2, timeout=30)
        out["accounts"][tag] = em; out["tokens"][tag] = tok
    # contador
    email, uid, h = signup("cont")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "contabil", "nome": "TEST_ Contabil 126", "registro": {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": True}}, headers=h, timeout=30)
    r.raise_for_status(); out["offices"].append(r.json()["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    out["accounts"]["cont"] = email
    # consumidor novo
    email, uid, h = signup("consu")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    out["accounts"]["consu"] = email
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps({"accounts": out["accounts"], "tokens": out["tokens"]}, indent=1))
