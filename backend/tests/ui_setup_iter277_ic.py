"""Iter277 UI: 'up' cria dono TEST_ de contabilidade com certificado de teste, requisitos confirmados, vinculados (ativa/sem/mensagem) e 1 fatura aberta.
Token em /tmp/ui277.json. 'down' apaga só o que foi criado aqui."""
import datetime as dt
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests  # noqa: E402
from test_iter277_integra_contador import API, IC, _cnpj, _pfx, seed  # noqa: E402

F = "/tmp/ui277.json"
if sys.argv[1] == "up":
    uid, tok = seed.criar_usuario("TEST_ Iter277 UI Dono")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", json={"name": "TEST_ Iter277 UI Contábil", "kind": "contabil"}, headers=h, timeout=60).json()["office_id"]
    requests.post(f"{API}/me/private-ack", headers=h, timeout=30)
    cn = _cnpj()
    r = requests.put(IC, json={"cnpj_autor": cn, "confirmacoes": {"conta_serpro": True, "procuracao": True}}, headers=h, timeout=60)
    r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST UI CONTABIL LTDA:{cn}", "s1"), "senha": "s1"}, headers=h, timeout=60)
    print("cert", r.status_code, "pronto", r.json().get("pronto"))
    hoje = dt.date.today()
    now = dt.datetime.now(dt.timezone.utc)
    base = {"office_id": oid, "client_id": None, "criado_em": now, "removido_em": None, "por": uid}
    vs = [{"nome": "TEST_ Padaria Sol", "procuracao": {"status": "ativa", "ate": (hoje + dt.timedelta(days=12)).strftime("%d/%m/%Y")}, "caixa_nova_em": now},
          {"nome": "TEST_ Mercado Lua", "procuracao": {"status": "ativa", "ate": (hoje + dt.timedelta(days=200)).strftime("%d/%m/%Y")}},
          {"nome": "TEST_ Oficina Sem Proc", "procuracao": {"status": "sem_procuracao", "mensagem": "Nenhuma procuração ativa deste cliente para o escritório."}},
          {"nome": "TEST_ Cliente Novo", "procuracao": {"status": "nao_verificada"}}]
    seed.db.integra_vinculados.insert_many([{**base, **v, "vinc_id": f"icv_u{uuid.uuid4().hex[:10]}", "documento": _cnpj()} for v in vs])
    ant = (hoje.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    seed.db.integra_contador_faturas.insert_one({"fatura_id": f"icf_TEST{uuid.uuid4().hex[:8]}", "office_id": oid, "meses": [ant], "requisicoes": 12, "valor_centavos": 640,
                                                 "invoice_url": "https://example.test/fatura", "status": "aberta", "criada_em": now})
    seed.db.integra_contador_cobranca.insert_one({"office_id": oid, "mes": hoje.strftime("%Y-%m"), "tipo": "Consultar", "servico": "procuracoes", "valor_centavos": 48,
                                                  "contribuinte": "0000", "user_id": uid, "em": now})
    json.dump({"uid": uid, "oid": oid, "token": tok}, open(F, "w"))
    print("up", oid)
else:
    st = json.load(open(F))
    for col in ("integra_contador", "integra_vinculados", "integra_contador_cobranca", "integra_contador_log", "integra_contador_faturas"):
        seed.db[col].delete_many({"office_id": st["oid"]})
    seed.db.notifications.delete_many({"user_id": st["uid"]})
    seed.apagar(st["uid"], [st["oid"]])
    print("down ok")
