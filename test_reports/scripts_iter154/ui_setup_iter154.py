"""Conta TEST para a UI iter154 (carta com prazo vencido/no prazo + leitura com guia paga em dobro).
Uso: python ui_setup_iter154.py  |  python ui_setup_iter154.py cleanup <uid> <ppp> <docs,separados,por,virgula> <pedido>"""
import io
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401,E402
import requests  # noqa: E402
from test_iter153_carne_senha_entrega_rh import BASE, DB, _pdf, _png_guia  # noqa: E402
from test_iter151_teto_carta_assinada import assinado_pyhanko, CONF  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    uid, ppp, docs, pid = sys.argv[2], sys.argv[3], sys.argv[4].split(","), sys.argv[5]
    DB.ppp_analyses.delete_many({"ppp_id": ppp, "user_id": uid})
    DB.documents.delete_many({"doc_id": {"$in": docs}, "user_id": uid})
    DB.servico_pedidos.delete_many({"pedido_id": pid, "user_id": uid})
    for c in ("cartas_entregas", "pin_reset_codes", "user_sessions", "notifications", "simulacoes"):
        DB[c].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleaned")
    sys.exit()

suf = uuid.uuid4().hex[:6]
r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_ui154_{suf}@exemplo.com", "password": "Teste123!", "name": "TEST UI154 Maria", "accept_terms": True}, timeout=30)
r.raise_for_status()
j = r.json()
uid, h = j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "consumidor"}})
requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
cpf = DB.users.find_one({"user_id": uid})["cpf"]
t = datetime.now(timezone.utc)
ppp = f"ppp_test{uuid.uuid4().hex[:8]}"
DB.ppp_analyses.insert_one({"ppp_id": ppp, "analysis_id": ppp, "user_id": uid, "status": "liberado", "conferencia": CONF, "files": ["TEST.pdf"], "value": 300.0, "created_at": t})
signed = assinado_pyhanko(_pdf(["TEST Carta UI154", "Pedido de correcao do PPP."]))
ra = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": ppp}, files={"file": ("c.pdf", signed, "application/pdf")}, headers=h, timeout=30)
ents = {}
for nome, dias in (("vencida", 35), ("recente", 3)):
    eid = f"ce_test{uuid.uuid4().hex[:10]}"
    DB.cartas_entregas.insert_one({"entrega_id": eid, "user_id": uid, "ppp_id": ppp, "para": f"test_rh_{nome}_{suf}@exemplo.com", "empresa": "TEST", "email_id": "TEST",
                                   "sha256": "x", "enviado_em": t - timedelta(days=dias), "aberturas": [], "respondida_em": None, "aviso_prazo_em": None})
    ents[nome] = eid
pid = f"sp_test{uuid.uuid4().hex[:8]}"
DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "simulacao-beneficio", "nome": "TEST simulacao", "centavos": 100,
                               "forma": "PIX", "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
docs = []
up = lambda n, d, m, k: docs.append(requests.post(f"{BASE}/upload", files={"file": (n, d, m)}, data={"kind": k}, headers=h, timeout=60).json()["doc_id"])
rem = [f"{m:02d}/2019   2.500,00" for m in range(1, 13)]
up("cnis.pdf", _pdf(["CADASTRO NACIONAL DE INFORMAÇÕES SOCIAIS - CNIS", "Extrato Previdenciário", "Nome: MARIA TEST IT154   Nascimento: 10/05/1970   Sexo: Feminino",
                     "Seq 1  Empregador: ACME COMERCIO LTDA  CNPJ 12.345.678/0001-90", "Data Início: 01/01/2019   Data Fim: 31/12/2019   Última Remuneração: 12/2019",
                     "Remunerações (competência  salário de contribuição):"] + rem), "application/pdf", "cnis")
for comp, pago in (("04/2022", "15/05/2022"), ("04/2022", "20/05/2022")):
    b = io.BytesIO()
    _png_guia(comp, pago).save(b, "PNG")
    up(f"g_{pago.replace('/', '')}.png", b.getvalue(), "image/png", "guia_inss")
rd = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=h, timeout=280)
print(json.dumps({"uid": uid, "cpf": cpf, "ppp": ppp, "assinada": ra.status_code, "ents": ents, "docs": ",".join(docs), "pedido": pid,
                  "leitura": rd.status_code, "dup": (rd.json().get("guias") or {}).get("duplicadas") if rd.ok else rd.text[:200]}))
