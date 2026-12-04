"""UI setup iter124 (Início por perfil): contas TEST_ contabil/empresa com e sem espaço; `cleanup` apaga só pelos ids gravados."""
import json, os, sys, uuid
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB, gerar_cnpj
ARQ = "/tmp/it124_setup.json"


def signup(tag):
    email = f"test_it124_{tag}_{uuid.uuid4().hex[:6]}@example.com"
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
        for o in DB.offices.find({"owner_user_id": uid}, {"_id": 0, "office_id": 1}):
            DB.office_clients.delete_many({"office_id": o["office_id"]})
            DB.office_members.delete_many({"office_id": o["office_id"]})
            DB.offices.delete_one({"office_id": o["office_id"]})
        DB.registros_profissionais.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("removidos", len(d["users"]), "users", len(d["offices"]), "offices")
else:
    out = {"users": [], "offices": [], "accounts": {}}
    for tag in ["contabil", "empresa", "contabilsem", "empresasem"]:
        kind = tag.replace("sem", "")
        email, uid, h = signup(tag)
        out["users"].append(uid)
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": kind}, headers=h, timeout=30)
        print(tag, "perfil-inicial", r.status_code, r.text[:80])
        me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json()
        print("   /auth/me perfil_inicial =", me.get("perfil_inicial") if isinstance(me, dict) else me)
        if not tag.endswith("sem"):
            body = {"catalogo": kind, "nome": f"TEST_ Espaco {kind} 124"}
            if kind == "empresa":
                body["cnpj"] = gerar_cnpj()
            else:
                body["registro"] = {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": True}
            r = requests.post(f"{BASE}/espacos", json=body, headers=h, timeout=30)
            print("   espacos", r.status_code, r.text[:120])
            oid = r.json()["office_id"]
            out["offices"].append(oid)
            if kind == "contabil":
                for i in range(6):
                    c = requests.post(f"{BASE}/office/clients", json={"name": f"TEST_ Cliente {i}", "contact": f"c{i}@ex.com" if i % 2 == 0 else ""}, headers=h, timeout=30)
                    print("   cliente", i, c.status_code)
            sv = requests.get(f"{BASE}/espaco/servicos", headers=h, timeout=30).json()
            print("   servicos", sv.get("kind"), [(x["slug"], x.get("pode"), x.get("ordem")) for x in sv.get("servicos", [])])
            bi = requests.get(f"{BASE}/office/billing", headers=h, timeout=30)
            print("   billing", bi.status_code, (bi.json().get("saldo") if bi.status_code == 200 else bi.text[:100]))
            cl = requests.get(f"{BASE}/office/clients", headers=h, timeout=30)
            print("   clients", cl.status_code, len(cl.json()) if cl.status_code == 200 else cl.text[:100])
            mine = requests.get(f"{BASE}/offices/mine", headers=h, timeout=30).json()
            print("   mine", [(m.get("office_id"), m.get("kind"), m.get("name"), m.get("role")) for m in mine])
            esp = requests.get(f"{BASE}/espacos", headers=h, timeout=30).json()
            print("   espacos atual", [(e.get("office_id"), e.get("atual")) for e in esp.get("espacos", [])])
        out["accounts"][tag] = email
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps(out["accounts"], indent=1))
