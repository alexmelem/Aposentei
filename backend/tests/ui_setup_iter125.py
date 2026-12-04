"""UI setup iter125 (correções do Início por perfil): contador com espaço contábil + empresa (empresa ativo) e contador com CRC suspenso.
`cleanup` apaga só pelos ids gravados em /tmp/it125_setup.json."""
import json, os, sys, uuid
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB, gerar_cnpj
ARQ = "/tmp/it125_setup.json"


def signup(tag):
    email = f"test_it125_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    return email, r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}


def espaco(h, kind, nome):
    body = {"catalogo": kind, "nome": nome}
    if kind == "empresa":
        body["cnpj"] = gerar_cnpj()
    else:
        body["registro"] = {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": True}
    r = requests.post(f"{BASE}/espacos", json=body, headers=h, timeout=30)
    r.raise_for_status()
    return r.json()["office_id"]


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(ARQ))
    for oid in d["offices"]:
        DB.office_clients.delete_many({"office_id": oid})
        DB.office_members.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for uid in d["users"]:
        DB.registros_declarados.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("removidos", len(d["users"]), "users", len(d["offices"]), "offices")
else:
    out = {"users": [], "offices": [], "accounts": {}}
    # 1) contador com contábil + empresa (empresa criado por último = ativo)
    email, uid, h = signup("troca")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=h, timeout=30)
    out["offices"].append(espaco(h, "contabil", "TEST_ Contabil Troca 125"))
    requests.post(f"{BASE}/office/clients", json={"name": "TEST_ Cliente Troca", "contact": "t@ex.com"}, headers=h, timeout=30)
    out["offices"].append(espaco(h, "empresa", "TEST_ Empresa Troca 125"))
    print("troca espacos", [(e["nome"], e["tipo"], e["atual"]) for e in requests.get(f"{BASE}/espacos", headers=h, timeout=30).json()["espacos"]])
    print("ack", requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30).status_code)
    out["accounts"]["troca"] = email
    # 2) contador com CRC em análise (espaço suspenso)
    email, uid, h = signup("susp")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=h, timeout=30)
    out["offices"].append(espaco(h, "contabil", "TEST_ Contabil Suspenso 125"))
    r = DB.registros_declarados.update_many({"user_id": uid, "tipo": "CRC"}, {"$set": {"estado": "em_analise"}})
    print("susp registro atualizado", r.modified_count)
    print("susp espacos", requests.get(f"{BASE}/espacos", headers=h, timeout=30).json()["espacos"])
    print("ack", requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30).status_code)
    out["accounts"]["susp"] = email
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps(out["accounts"], indent=1))
