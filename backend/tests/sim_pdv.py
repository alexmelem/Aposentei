# Simulação do PDV: caixa, venda com troco, crediário, idempotência, sangria e fechamento. Limpa só os dados TEST_ criados.
import sys, uuid
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t
from pymongo import MongoClient
import os
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

uid, em, h = t.mk_user("empresa", "pdv")
oid = t.mk_office(h, "TEST_pdv Loja", "empresa")
H = {**h, "X-Office-Id": oid}
A = t.API
try:
    r = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Caneta", "preco": 2.5, "codigo_barras": "7891234567895"}); assert r.ok, r.text
    it = r.json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{it}/mov", headers=H, json={"tipo": "entrada", "qtd": 10})
    assert requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Dup", "codigo_barras": "7891234567895"}).status_code == 409
    assert requests.get(f"{A}/office/pdv/produto?codigo=7891234567895", headers=H).json()["item"]["item_id"] == it
    assert requests.get(f"{A}/office/pdv/produto?codigo=000", headers=H).status_code == 404
    u = uuid.uuid4().hex
    venda = {"client_uuid": u, "itens": [{"item_id": it, "qtd": 4}], "desconto": 1, "pagamentos": [{"forma": "dinheiro", "valor": 20}]}
    assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda).status_code == 409  # sem caixa
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 50}).ok
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 50}).status_code == 409
    v = requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda).json()
    assert v["total"] == 9 and v["troco"] == 11, v
    assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda).json().get("repetida")  # reenvio não duplica
    est = requests.get(f"{A}/office/gestao/estoque", headers=H).json()["itens"][0]
    assert est["saldo"] == 6, est
    bad = {**venda, "client_uuid": uuid.uuid4().hex, "pagamentos": [{"forma": "pix", "valor": 20}]}
    assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=bad).json()["detail"]["codigo"] == "PD-09"
    cred = {**venda, "client_uuid": uuid.uuid4().hex, "pagamentos": [{"forma": "crediario", "valor": 9}]}
    assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=cred).json()["detail"]["codigo"] == "PD-10"
    mix = {**venda, "client_uuid": uuid.uuid4().hex, "pagamentos": [{"forma": "pix", "valor": 5}, {"forma": "dinheiro", "valor": 10}]}
    m = requests.post(f"{A}/office/pdv/vendas", headers=H, json=mix).json(); assert m["troco"] == 6, m
    assert requests.post(f"{A}/office/pdv/caixa/mov", headers=H, json={"tipo": "sangria", "valor": 1000}).status_code == 422
    c = requests.post(f"{A}/office/pdv/caixa/mov", headers=H, json={"tipo": "sangria", "valor": 30, "motivo": "banco"}).json()["caixa"]
    assert c["dinheiro_gaveta"] == 50 + 9 + 4 - 30, c  # abertura + dinheiro líquido das vendas - sangria
    dia = requests.get(f"{A}/office/pdv/vendas", headers=H).json()
    assert dia["quantidade"] == 2 and dia["por_forma"]["pix"] == 5, dia
    lanc = list(db.gestao_lanc.find({"office_id": oid, "origem": "pdv"}))
    assert len(lanc) == 3 and all(l["pago_em"] for l in lanc), lanc
    # desfazer venda: estoque volta, caixa e financeiro ajustados, não cancela duas vezes
    vid = m["venda_id"]
    assert requests.post(f"{A}/office/pdv/vendas/{vid}/cancelar", headers=H, json={"motivo": "x"}).status_code == 422
    cc = requests.post(f"{A}/office/pdv/vendas/{vid}/cancelar", headers=H, json={"motivo": "cliente desistiu"}).json()
    assert cc["ok"] and cc["caixa_ajustado"], cc
    assert requests.post(f"{A}/office/pdv/vendas/{vid}/cancelar", headers=H, json={"motivo": "de novo"}).json()["detail"]["codigo"] == "PD-13"
    assert requests.get(f"{A}/office/gestao/estoque", headers=H).json()["itens"][0]["saldo"] == 6
    assert db.gestao_lanc.count_documents({"office_id": oid, "origem": "pdv", "removido_em": None}) == 1
    dia = requests.get(f"{A}/office/pdv/vendas", headers=H).json()
    assert dia["quantidade"] == 1 and dia["canceladas"] == 1 and dia["por_forma"]["pix"] == 0, dia
    assert requests.post(f"{A}/office/pdv/vendas/{vid}/nfce", headers=H, json={}).status_code == 404  # cancelada não emite
    assert requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/nfce", headers=H, json={}).json()["detail"]["codigo"] == "NF-06"  # sem emitente
    assert requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/whatsapp", headers=H, json={"telefone": "11999998888"}).json()["detail"]["codigo"] == "FC-01"
    f = requests.post(f"{A}/office/pdv/caixa/fechar", headers=H, json={"dinheiro": 30, "pix": 5}).json()["caixa"]
    assert f["status"] == "fechado" and f["conferencia"]["dinheiro"]["diferenca"] == -3 + 4, f  # venda cancelada (4 em dinheiro) saiu do esperado
    # cancelar NFC-e + desfazer venda: prazo de 30 min, motivo de 15 letras, nota já cancelada desfaz direto
    from datetime import datetime, timezone, timedelta
    V2 = v["venda_id"]; URL = f"{A}/office/pdv/vendas/{V2}/nfce/cancelar"
    assert requests.post(URL, headers=H, json={"motivo": "erro qualquer coisa"}).json()["detail"]["codigo"] == "PD-23"  # sem nota
    db.pdv_vendas.update_one({"venda_id": V2}, {"$set": {"nfce": {"id": "TEST_nf", "status": "autorizado", "em": (datetime.now(timezone.utc) - timedelta(minutes=40)).isoformat()}}})
    assert requests.post(f"{A}/office/pdv/vendas/{V2}/cancelar", headers=H, json={"motivo": "teste"}).json()["detail"]["codigo"] == "PD-14"
    assert requests.post(URL, headers=H, json={"motivo": "curto"}).status_code == 422
    assert requests.post(URL, headers=H, json={"motivo": "cliente desistiu da compra"}).json()["detail"]["codigo"] == "PD-24"
    db.pdv_vendas.update_one({"venda_id": V2}, {"$set": {"nfce.cancelada": True}})
    cn = requests.post(URL, headers=H, json={"motivo": "cliente desistiu da compra"}).json()
    assert cn["ok"] and cn["nfce_cancelada"] and not cn["caixa_ajustado"], cn
    assert requests.get(f"{A}/office/gestao/estoque", headers=H).json()["itens"][0]["saldo"] == 10
    assert requests.post(URL, headers=H, json={"motivo": "cliente desistiu da compra"}).json()["detail"]["codigo"] == "PD-13"
    print("pdv ok")
finally:
    for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "pdv_caixas", "pdv_vendas"):
        db[col].delete_many({"office_id": oid})
    db.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{oid}:"}})
    db.pdv_seq.delete_one({"_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_"}})
    db.users.delete_one({"user_id": uid, "email": em})
