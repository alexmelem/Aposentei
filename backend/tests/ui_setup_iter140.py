"""UI setup iter140 (após ui_setup_iter134.py setup): liga a marca própria do escritório TEST_, cor+logo, cria transferência vinculada e
devolve a versão final ao cliente. Uso: python ui_setup_iter140.py setup | cleanup. Grava /tmp/it140_ui.json."""
import json, os, sys
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter140_marca_telas_curadoria import BASE, DB, S, login, png

F = "/tmp/it140_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]
if cmd == "cleanup":
    o = json.load(open(F))
    for t in o["transf"]:
        DB.transferencias.delete_one({"transf_id": t})
    for p in o["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    DB.offices.update_one({"office_id": S["office_id"]}, {"$set": o["orig"]})
    if o["sub"] is None:
        DB.subscriptions.delete_one({"office_id": S["office_id"]})
    else:
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"marca_propria": o["sub"]}})
    print("cleanup ok")
    sys.exit(0)
orig = DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "brand_color": 1, "brand_logo_path": 1, "brand_cores_sugeridas": 1})
sub = DB.subscriptions.find_one({"office_id": S["office_id"]}, {"_id": 0, "marca_propria": 1})
out = {"orig": {k: orig.get(k) for k in ("brand_color", "brand_logo_path", "brand_cores_sugeridas")}, "sub": None if sub is None else bool(sub.get("marca_propria")), "transf": [], "pecas": []}
DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"office_id": S["office_id"], "marca_propria": True}}, upsert=True)
cli, esc = login(S["email"], "TEST_senha123"), login(S["o_email"], "TEST_senha123")
requests.post(f"{BASE}/office/marca", json={"cor": "#1F5A8B"}, headers=esc, timeout=30).raise_for_status()
requests.post(f"{BASE}/office/marca/logo", files={"file": ("TEST_logo.png", png((200, 60, 40)), "image/png")}, headers=esc, timeout=60).raise_for_status()
r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio"], "consentimento": True}, headers=cli, timeout=30).json()
out["transf"].append(r["transf_id"])
requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": r["codigo"]}, headers=esc, timeout=30).raise_for_status()
p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1})
r2 = requests.post(f"{BASE}/office/pecas/{S['peca_id']}/revisar", json={"secoes": [{"titulo": s["titulo"], "paragrafos": s["paragrafos"]} for s in p["secoes"]],
                   "pendencias": [], "transf_id": r["transf_id"], "enviar_cliente": True}, headers=esc, timeout=60).json()
out["pecas"].append(r2["enviada_ao_cliente"]["peca_id"])
out.update({"transf_id": r["transf_id"], "final": r2["enviada_ao_cliente"]["peca_id"],
            "token": requests.post(f"{BASE}/auth/login", json={"email": S["email"], "password": "TEST_senha123"}, timeout=30).json()["session_token"]})
json.dump(out, open(F, "w"), indent=1)
print(json.dumps({k: out[k] for k in ("transf_id", "final")}))
