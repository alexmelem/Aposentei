# Iter420: PDV desfazer venda (cancelar), NFC-e da venda (validações, sem emitir na ACBr), WhatsApp do comprovante, DANFE público e NCM no estoque.
import sys, uuid
from datetime import datetime, timezone
import pytest, requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

A, DB = t.API, t.DB
CREATED = {"users": [], "offices": [], "os": [], "emit": []}


def member(oid, role, tag):
    uid, em, h = t.mk_user(tag)
    CREATED["users"].append((uid, em))
    DB.office_members.insert_one({"office_id": oid, "user_id": uid, "email": em, "role": role, "status": "ativo", "created_at": datetime.now(timezone.utc), "TEST_i420": True})
    return uid, h


def venda(h, itens, pags, os_id=None, desconto=0):
    body = {"client_uuid": uuid.uuid4().hex, "itens": itens, "desconto": desconto, "pagamentos": pags}
    if os_id:
        body["os_id"] = os_id
    r = requests.post(f"{A}/office/pdv/vendas", headers=h, json=body, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def mk_os(oid, valor=80):
    os_id = f"os_TEST_{uuid.uuid4().hex[:8]}"
    DB.servico_os.insert_one({"office_id": oid, "os_id": os_id, "numero": 9000 + len(CREATED["os"]), "descricao": "TEST serviço", "cliente": "TEST cli", "valor": valor,
                              "status": "realizada", "historico": [], "criado_em": datetime.now(timezone.utc)})
    CREATED["os"].append(os_id)
    return os_id


@pytest.fixture(scope="module")
def env():
    uid, em, h = t.mk_user("empresa", "pdv420")
    CREATED["users"].append((uid, em))
    oid = t.mk_office(h, "TEST_i420 Loja", "empresa")
    CREATED["offices"].append(oid)
    DB.subscriptions.update_one({"office_id": oid, "TEST_i415": True}, {"$set": {"assentos_extra": 10, "status": "ativa"}})
    r = requests.post(f"{A}/office/gestao/estoque", headers=h, json={"nome": "TEST Caneta420", "preco": 5, "codigo_barras": f"78{uuid.uuid4().int % 10**11:011d}"})
    assert r.ok, r.text
    it = r.json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{it}/mov", headers=h, json={"tipo": "entrada", "qtd": 20})
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=h, json={"abertura": 100}).ok
    yield {"uid": uid, "h": h, "oid": oid, "it": it}
    for o in CREATED["offices"]:
        for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "pdv_caixas", "pdv_vendas"):
            DB[col].delete_many({"office_id": o})
        DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{o}:"}})
        DB.pdv_seq.delete_one({"_id": o})
        DB.office_members.delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        DB.offices.delete_one({"office_id": o, "name": {"$regex": "^TEST_"}})
    DB.servico_os.delete_many({"os_id": {"$in": CREATED["os"]}})
    DB.nfse_emitentes.delete_many({"_id": {"$in": CREATED["emit"]}})
    for u, e in CREATED["users"]:
        DB.users.delete_one({"user_id": u, "email": e})


def saldo(h, it):
    return next(i for i in requests.get(f"{A}/office/gestao/estoque", headers=h).json()["itens"] if i["item_id"] == it)["saldo"]


class TestCancelar:
    # cancelamento com OS faturada, caixa aberto: estoque, financeiro, caixa, OS e listagem
    def test_cancel_full_flow(self, env):
        h, it, oid = env["h"], env["it"], env["oid"]
        os_id = mk_os(oid)
        s0 = saldo(h, it)
        v = venda(h, [{"item_id": it, "qtd": 2}], [{"forma": "dinheiro", "valor": 50}, {"forma": "pix", "valor": 40}], os_id=os_id)
        assert v["total"] == 90 and v["troco"] == 0
        assert DB.servico_os.find_one({"os_id": os_id})["status"] == "faturada"
        assert saldo(h, it) == s0 - 2
        cx0 = DB.pdv_caixas.find_one({"office_id": oid, "status": "aberto"})
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "TEST desistiu"})
        assert r.status_code == 200 and r.json() == {"ok": True, "caixa_ajustado": True}, r.text
        assert saldo(h, it) == s0
        mov = DB.gestao_mov.find_one({"office_id": oid, "item_id": it, "tipo": "entrada", "nf.tipo": "Cancelamento venda PDV", "nf.venda_id": v["venda_id"]})
        assert mov, list(DB.gestao_mov.find({"office_id": oid, "item_id": it}, {"_id": 0}))[-1]
        lancs = list(DB.gestao_lanc.find({"lanc_id": {"$in": v["lancamentos"]}}))
        assert len(lancs) == 2 and all(l.get("removido_em") for l in lancs)
        cx1 = DB.pdv_caixas.find_one({"caixa_id": cx0["caixa_id"]})
        assert round(cx0["esperado"]["dinheiro"] - cx1["esperado"]["dinheiro"], 2) == 50 and round(cx0["esperado"]["pix"] - cx1["esperado"]["pix"], 2) == 40
        assert cx1["vendas"] == cx0["vendas"] - 1 and cx1.get("canceladas", 0) == cx0.get("canceladas", 0) + 1
        o = DB.servico_os.find_one({"os_id": os_id})
        os_ok = o["status"] == "realizada" and o.get("venda_id") is None
        # venda só de serviço (OS nova) para o teste PD-17
        v2 = venda(h, [], [{"forma": "pix", "valor": 80}], os_id=mk_os(oid))
        assert v2["total"] == 80
        env["v_os_servico"] = v2["venda_id"]
        dia = requests.get(f"{A}/office/pdv/vendas", headers=h).json()
        row = next(x for x in dia["vendas"] if x["venda_id"] == v["venda_id"])
        assert row["cancelada"] is True and row["motivo_cancel"] == "TEST desistiu" and "cancelada_em" not in row
        assert dia["canceladas"] >= 1 and all(x["venda_id"] != v["venda_id"] for x in dia["vendas"] if not x["cancelada"])
        assert dia["total"] == round(sum(x["total"] for x in dia["vendas"] if not x["cancelada"]), 2)
        assert os_ok, f"OS ficou {o['status']} após cancelar a venda (venda não grava os_id)"

    def test_second_cancel_409(self, env):
        h, it = env["h"], env["it"]
        v = venda(h, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        assert requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "abc"}).status_code == 200
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "abc"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PD-13"
        assert requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "ab"}).status_code == 422

    def test_nfce_blocks_cancel_and_reemit(self, env):
        h, it = env["h"], env["it"]
        v = venda(h, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        DB.pdv_vendas.update_one({"venda_id": v["venda_id"]}, {"$set": {"nfce": {"id": "TEST_nf1", "numero": 1, "status": "autorizado", "token": "TEST_tok_" + uuid.uuid4().hex}}})
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "abc"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PD-14"
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/nfce", headers=h, json={})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PD-16"
        lst = requests.get(f"{A}/office/pdv/vendas", headers=h).json()["vendas"]
        row = next(x for x in lst if x["venda_id"] == v["venda_id"])
        assert row["nfce"]["id"] == "TEST_nf1" and "token" not in row["nfce"]

    def test_other_seller_403_own_seller_ok(self, env):
        oid, it = env["oid"], env["it"]
        _, h1 = member(oid, "advogado", "s1")
        _, h2 = member(oid, "advogado", "s2")
        assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=h1, json={"abertura": 0}).ok
        v = venda(h1, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h2, json={"motivo": "abc"})
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "PD-15", r.text
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h1, json={"motivo": "abc"})
        assert r.status_code == 200, r.text
        v2 = venda(h1, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        r = requests.post(f"{A}/office/pdv/vendas/{v2['venda_id']}/cancelar", headers=env["h"], json={"motivo": "dono"})
        assert r.status_code == 200, r.text  # dono cancela venda de outro vendedor
        env["v_s1"] = v2["venda_id"]

    def test_apoio_blocked(self, env):
        _, ha = member(env["oid"], "apoio", "ap")
        v = venda(env["h"], [{"item_id": env["it"], "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        for path in ("cancelar", "nfce", "whatsapp"):
            r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/{path}", headers=ha, json={"motivo": "abc", "telefone": "11999998888"})
            assert r.status_code == 403, (path, r.text)
        env["v_open"] = v["venda_id"]

    def test_cross_office_404(self, env):
        uid, em, hx = t.mk_user("empresa", "pdv420x")
        CREATED["users"].append((uid, em))
        CREATED["offices"].append(t.mk_office(hx, "TEST_i420 Outra", "empresa"))
        for path in ("cancelar", "nfce", "whatsapp"):
            r = requests.post(f"{A}/office/pdv/vendas/{env['v_open']}/{path}", headers=hx, json={"motivo": "abc", "telefone": "11999998888"})
            assert r.status_code == 404, (path, r.text)

    def test_cancel_after_caixa_closed(self, env):
        h, it = env["h"], env["it"]
        v = venda(h, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        assert requests.post(f"{A}/office/pdv/caixa/fechar", headers=h, json={"dinheiro": 0}).ok
        s0 = saldo(h, it)
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/cancelar", headers=h, json={"motivo": "caixa fechado"})
        assert r.status_code == 200 and r.json()["caixa_ajustado"] is False, r.text
        assert saldo(h, it) == s0 + 1
        assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=h, json={"abertura": 0}).ok


class TestNfceZap:
    # NFC-e: só validações (sem emitente, sem NCM, só serviço); não chega a emitir na ACBr
    def test_nfce_validations(self, env):
        h, oid, it = env["h"], env["oid"], env["it"]
        v = venda(h, [{"item_id": it, "qtd": 1}], [{"forma": "dinheiro", "valor": 5}])
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/nfce", headers=h, json={})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "NF-06"
        res = DB.nfse_emitentes.insert_one({"office_id": oid, "cnpj": "11222333000181", "razao": "TEST emit", "removido_em": None, "TEST_i420": True})
        CREATED["emit"].append(res.inserted_id)
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/nfce", headers=h, json={"cpf": "52998224725"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PD-18" and "TEST Caneta420" in r.json()["detail"]["texto"]
        r = requests.post(f"{A}/office/pdv/vendas/{env['v_os_servico']}/nfce", headers=h, json={})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PD-17"
        # com NCM o fluxo segue para nfe_guiada, que para no cadastro incompleto do emitente (sem endereço): nada de ACBr
        assert requests.patch(f"{A}/office/gestao/estoque/{it}", headers=h, json={"ncm": "96081000"}).ok
        r = requests.post(f"{A}/office/pdv/vendas/{v['venda_id']}/nfce", headers=h, json={})
        print("nfce com NCM:", r.status_code, r.text[:300])
        assert r.status_code in (403, 404, 409, 422) and r.status_code != 500
        assert not (DB.pdv_vendas.find_one({"venda_id": v["venda_id"]}).get("nfce") or {}).get("id")
        assert DB.gestao_estoque.find_one({"item_id": it})["saldo"] == saldo(h, it)

    def test_nfce_cancelled_sale_404(self, env):
        r = requests.post(f"{A}/office/pdv/vendas/{env['v_s1']}/nfce", headers=env["h"], json={})
        assert r.status_code == 404

    def test_whatsapp(self, env):
        h, oid = env["h"], env["oid"]
        r = requests.post(f"{A}/office/pdv/vendas/{env['v_open']}/whatsapp", headers=h, json={"telefone": "11999998888"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "FC-01"
        assert requests.post(f"{A}/office/pdv/vendas/{env['v_open']}/whatsapp", headers=h, json={"telefone": "123"}).status_code == 422
        DB.offices.update_one({"office_id": oid}, {"$set": {"wa": {"instance": "TEST_inst"}}})
        r = requests.post(f"{A}/office/pdv/vendas/{env['v_open']}/whatsapp", headers=h, json={"telefone": "abcdefg1234"})
        code = r.json()["detail"]["codigo"]
        DB.offices.update_one({"office_id": oid}, {"$unset": {"wa": ""}})
        if code == "FC-01":
            pytest.skip("ZAP provider não configurado no ambiente: PD-20 inalcançável")
        assert r.status_code == 422 and code == "PD-20"

    def test_public_danfe_unknown_404(self):
        assert requests.get(f"{A}/pdv/nfce/{uuid.uuid4().hex}").status_code == 404
        assert requests.get(f"{A}/pdv/nfce/TEST_tok_inexistente").status_code == 404

    def test_estoque_ncm_post_patch(self, env):
        h = env["h"]
        r = requests.post(f"{A}/office/gestao/estoque", headers=h, json={"nome": "TEST NCM420", "preco": 1, "ncm": "1234.56.78"})
        assert r.ok, r.text
        iid = r.json()["item_id"]
        row = next(i for i in requests.get(f"{A}/office/gestao/estoque", headers=h).json()["itens"] if i["item_id"] == iid)
        print("ncm salvo:", row.get("ncm"))
        assert row.get("ncm") in ("1234.56.78", "12345678")
        assert requests.patch(f"{A}/office/gestao/estoque/{iid}", headers=h, json={"ncm": "87654321"}).ok
        row = next(i for i in requests.get(f"{A}/office/gestao/estoque", headers=h).json()["itens"] if i["item_id"] == iid)
        assert row["ncm"] == "87654321"
