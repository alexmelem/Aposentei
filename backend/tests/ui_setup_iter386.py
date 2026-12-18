# Iter386 UI setup: dono TEST_ (escritório contabil) com 3 pacotes TEST_ (vigente/vencido/esgotado) + apoio; e um dono sem pacotes. Uso: setup | clean
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, "/app/backend/tests")
from test_iter386_extrato_usuario_extra import API, db, mk_user  # noqa: E402

ST = "/tmp/iter386.json"
if sys.argv[1] == "setup":
    tag = uuid.uuid4().hex[:6]
    o_uid, _, o_tok = mk_user("dono")
    H = {"Authorization": f"Bearer {o_tok}"}
    oid = requests.post(f"{API}/offices", headers=H, json={"name": f"TEST_i386 Contabil {tag}", "kind": "contabil"}, timeout=30).json()["office_id"]
    a_uid, a_em, a_tok = mk_user("apoio")
    inv = requests.post(f"{API}/office/invites", headers=H, json={"email": a_em, "role": "apoio"}, timeout=30).json()
    requests.post(f"{API}/convites/{inv['invite_token']}/aceitar", headers={"Authorization": f"Bearer {a_tok}"}, timeout=30)
    e_uid, _, e_tok = mk_user("vazio")
    eoid = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {e_tok}"}, json={"name": f"TEST_i386 Vazio {tag}", "kind": "empresa"}, timeout=30).json()["office_id"]
    t = datetime.now(timezone.utc)
    g = lambda gid, conc, qtd, exp, paid, valor: {"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": conc, "bonus": 0,
                                                   "quantidade": qtd, "valor_pago": valor, "origem": f"TEST_{gid}", "ativo": True, "expira_em": exp, "paid_at": paid, "at": paid}
    grants = [g(f"gr_TEST_vig{tag}", 10, 7, t + timedelta(days=20), t - timedelta(days=345), 50.0),
              g(f"gr_TEST_venc{tag}", 5, 3, t - timedelta(days=2), t - timedelta(days=367), 25.0),
              g(f"gr_TEST_esg{tag}", 5, 0, t + timedelta(days=200), t - timedelta(days=165), 25.0)]
    db.credit_grants.insert_many([dict(x) for x in grants])
    usos = [{"office_id": oid, "grant_id": grants[0]["grant_id"], "motivo": m, "em": t - timedelta(hours=i + 1)} for i, m in enumerate(["ia-conversa", "ia-conversa", "leitura:abc"])] + \
           [{"office_id": oid, "grant_id": grants[1]["grant_id"], "motivo": "leitura:x", "em": t - timedelta(days=100 + i)} for i in range(2)] + \
           [{"office_id": oid, "grant_id": grants[2]["grant_id"], "motivo": "ia-conversa", "em": t - timedelta(days=10 + i)} for i in range(5)]
    db.credit_usos_extra.insert_many([dict(x) for x in usos])
    out = {"owner": {"user_id": o_uid, "token": o_tok, "office_id": oid}, "apoio": {"user_id": a_uid, "token": a_tok},
           "vazio": {"user_id": e_uid, "token": e_tok, "office_id": eoid}, "grants": [x["grant_id"] for x in grants]}
    json.dump(out, open(ST, "w"))
    print(json.dumps({"oid": oid, "eoid": eoid, "grants": out["grants"]}))
else:
    d = json.load(open(ST))
    db.credit_usos_extra.delete_many({"grant_id": {"$in": d["grants"]}})
    db.credit_grants.delete_many({"grant_id": {"$in": d["grants"]}})
    for k in ("owner", "vazio"):
        oid = d[k]["office_id"]
        db.billing_orders.delete_many({"office_id": oid})
        for c in ("office_members", "office_invites", "assento_presenca", "acesso_espaco_log", "subscriptions", "office_prefs"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i386"}})
    for k in ("owner", "apoio", "vazio"):
        db.user_sessions.delete_many({"user_id": d[k]["user_id"]})
        db.acesso_sessoes.delete_many({"user_id": d[k]["user_id"]})
        db.users.delete_one({"user_id": d[k]["user_id"], "name": {"$regex": "^TEST_i386"}})
    print("clean ok")
