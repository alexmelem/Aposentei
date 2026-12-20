# Iter416: PDV (caixa, produto por código, vendas) + Estoque com código de barras/SKU. Cria só dados TEST_ e apaga pelos ids.
import os, sys, uuid
import pytest, requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

A, DB = t.API, t.DB
CTX = {}


@pytest.fixture(scope="module", autouse=True)
def env():
    uid, em, h = t.mk_user("pdvA", "empresa")
    oid = t.mk_office(h, "TEST_pdv416 Loja A", "empresa")
    H = {**h, "X-Office-Id": oid}
    uidb, emb, hb = t.mk_user("pdvB", "empresa")
    oidb = t.mk_office(hb, "TEST_pdv416 Loja B", "empresa")
    HB = {**hb, "X-Office-Id": oidb}
    uide, eme, he = t.mk_user("pdvE", "escritorio")
    oide = t.mk_office(he, "TEST_pdv416 Escritorio", "escritorio")
    HE = {**he, "X-Office-Id": oide}
    # apoio no escritório empresa A
    uap, emap, hap = t.mk_user("pdvAp", "empresa")
    inv = requests.post(f"{A}/office/invites", headers=H, json={"email": emap, "role": "apoio"}, timeout=30)
    ap_ok = inv.ok and requests.post(f"{A}/convites/{inv.json().get('invite_token')}/aceitar", headers=hap, timeout=30).ok
    cli = requests.post(f"{A}/office/clients", headers=H, json={"name": "TEST_Cliente Crediario"}, timeout=30)
    CTX.update(H=H, HB=HB, HE=HE, HAP={**hap, "X-Office-Id": oid}, ap_ok=ap_ok, oid=oid, oidb=oidb,
               cli=cli.json().get("client_id") if cli.ok else None)
    r = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Caderno", "preco": 10, "codigo_barras": "7890000000017", "sku": "TSKU-1", "categoria": "Papelaria"})
    assert r.ok, r.text
    CTX["it"] = r.json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{CTX['it']}/mov", headers=H, json={"tipo": "entrada", "qtd": 20})
    yield
    for o in (oid, oidb, oide):
        for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "pdv_caixas", "pdv_vendas", "office_clients", "office_invites"):
            DB[col].delete_many({"office_id": o})
        DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{o}:"}})
        DB.pdv_seq.delete_one({"_id": o})
        DB.office_members.delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        DB.offices.delete_one({"office_id": o, "name": {"$regex": "^TEST_"}})
    DB.users.delete_many({"user_id": {"$in": [uid, uidb, uide, uap]}})


def venda(itens=None, pag=None, **kw):
    return {"client_uuid": uuid.uuid4().hex, "itens": itens or [{"item_id": CTX["it"], "qtd": 1}], "pagamentos": pag or [{"forma": "dinheiro", "valor": 10}], **kw}


# Estoque: cadastro com código de barras/SKU/categoria e edição
class TestEstoque:
    def test_item_fields_saved(self):
        it = [i for i in requests.get(f"{A}/office/gestao/estoque", headers=CTX["H"]).json()["itens"] if i["item_id"] == CTX["it"]][0]
        assert it["codigo_barras"] == "7890000000017" and it["sku"] == "TSKU-1" and it["categoria"] == "Papelaria" and it["saldo"] == 20

    def test_dup_barcode_409(self):
        r = requests.post(f"{A}/office/gestao/estoque", headers=CTX["H"], json={"nome": "TEST Dup", "codigo_barras": "7890000000017"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PD-01"

    def test_same_barcode_other_office_ok(self):
        r = requests.post(f"{A}/office/gestao/estoque", headers=CTX["HB"], json={"nome": "TEST B Caderno", "preco": 3, "codigo_barras": "7890000000017"})
        assert r.ok, r.text
        CTX["itb"] = r.json()["item_id"]

    def test_patch_edit_and_dup(self):
        r = requests.post(f"{A}/office/gestao/estoque", headers=CTX["H"], json={"nome": "TEST Lapis", "preco": 1.5, "codigo_barras": "7890000000024"})
        CTX["it2"] = r.json()["item_id"]
        p = requests.patch(f"{A}/office/gestao/estoque/{CTX['it2']}", headers=CTX["H"], json={"preco": 2, "sku": "LP-2", "categoria": "Escrita", "saldo": 999})
        assert p.ok, p.text
        it = [i for i in requests.get(f"{A}/office/gestao/estoque", headers=CTX["H"]).json()["itens"] if i["item_id"] == CTX["it2"]][0]
        assert it["preco"] == 2 and it["sku"] == "LP-2" and it["categoria"] == "Escrita" and it["saldo"] == 0
        d = requests.patch(f"{A}/office/gestao/estoque/{CTX['it2']}", headers=CTX["H"], json={"codigo_barras": "7890000000017"})
        assert d.status_code == 409 and d.json()["detail"]["codigo"] == "PD-01"
        same = requests.patch(f"{A}/office/gestao/estoque/{CTX['it2']}", headers=CTX["H"], json={"codigo_barras": "7890000000024"})
        assert same.ok  # mesmo código no próprio item

    def test_patch_empty_body_not_500(self):
        r = requests.patch(f"{A}/office/gestao/estoque/{CTX['it']}", headers=CTX["H"], json={})
        assert r.status_code < 500, f"{r.status_code} {r.text[:200]}"

    def test_patch_other_office_404(self):
        r = requests.patch(f"{A}/office/gestao/estoque/{CTX['it']}", headers=CTX["HB"], json={"preco": 0})
        assert r.status_code == 404


# Produto pelo leitor
class TestProduto:
    @pytest.mark.parametrize("cod", ["7890000000017", "TSKU-1", None])
    def test_find(self, cod):
        r = requests.get(f"{A}/office/pdv/produto", headers=CTX["H"], params={"codigo": cod or CTX["it"]})
        assert r.ok and r.json()["item"]["item_id"] == CTX["it"] and "office_id" not in r.json()["item"]

    def test_404(self):
        r = requests.get(f"{A}/office/pdv/produto", headers=CTX["H"], params={"codigo": "999999"})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PD-05"

    def test_isolation(self):
        r = requests.get(f"{A}/office/pdv/produto", headers=CTX["HB"], params={"codigo": "7890000000017"})
        assert r.json()["item"]["item_id"] == CTX["itb"]
        assert requests.get(f"{A}/office/pdv/produto", headers=CTX["HB"], params={"codigo": CTX["it"]}).status_code == 404


# Permissões
class TestPerm:
    def test_non_empresa_403(self):
        for m, u in (("get", "caixa"), ("post", "caixa/abrir"), ("get", "vendas"), ("get", "produto?codigo=1")):
            r = getattr(requests, m)(f"{A}/office/pdv/{u}", headers=CTX["HE"], json={} if m == "post" else None)
            assert r.status_code == 403 and r.json()["detail"]["codigo"] == "GE-01", (u, r.text)

    def test_apoio_blocked(self):
        if not CTX["ap_ok"]:
            pytest.skip("apoio invite failed")
        assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=CTX["HAP"], json={"abertura": 0}).status_code == 403
        assert requests.post(f"{A}/office/pdv/vendas", headers=CTX["HAP"], json=venda()).status_code == 403
        CTX["apoio_get_vendas"] = requests.get(f"{A}/office/pdv/vendas", headers=CTX["HAP"]).status_code

    def test_other_user_header_office_forbidden(self):
        r = requests.get(f"{A}/office/pdv/caixa", headers={**CTX["HB"], "X-Office-Id": CTX["oid"]})
        assert r.status_code in (403, 404) or r.json().get("caixa") is None


# Caixa + vendas (fluxo sequencial)
class TestFluxo:
    def test_01_no_caixa(self):
        r = requests.get(f"{A}/office/pdv/caixa", headers=CTX["H"]).json()
        assert r["caixa"] is None
        assert requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=venda()).json()["detail"]["codigo"] == "PD-03"
        assert requests.post(f"{A}/office/pdv/caixa/mov", headers=CTX["H"], json={"tipo": "suprimento", "valor": 1}).status_code == 409

    def test_02_abrir(self):
        r = requests.post(f"{A}/office/pdv/caixa/abrir", headers=CTX["H"], json={"abertura": 100})
        assert r.ok and r.json()["caixa"]["dinheiro_gaveta"] == 100
        d = requests.post(f"{A}/office/pdv/caixa/abrir", headers=CTX["H"], json={"abertura": 5})
        assert d.status_code == 409 and d.json()["detail"]["codigo"] == "PD-02"

    def test_03_validations(self):
        H = CTX["H"]
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(desconto=11)).json()["detail"]["codigo"] == "PD-07"
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(pag=[{"forma": "pix", "valor": 5}])).json()["detail"]["codigo"] == "PD-08"
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(pag=[{"forma": "credito", "valor": 12}])).json()["detail"]["codigo"] == "PD-09"
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(pag=[{"forma": "crediario", "valor": 10}])).json()["detail"]["codigo"] == "PD-10"
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(itens=[{"item_id": CTX["itb"], "qtd": 1}])).json()["detail"]["codigo"] == "PD-06"
        assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda(pag=[{"forma": "boleto", "valor": 10}])).status_code == 422

    def test_04_venda_dinheiro_idempotente(self):
        v = venda(itens=[{"item_id": CTX["it"], "qtd": 3}], pag=[{"forma": "dinheiro", "valor": 50}], desconto=5)
        r = requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=v).json()
        assert r["total"] == 25 and r["troco"] == 25 and r["bruto"] == 30 and "comprovante" in r and "Troco" in r["comprovante"]
        r2 = requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=v).json()
        assert r2.get("repetida") and r2["venda_id"] == r["venda_id"]
        assert DB.pdv_vendas.count_documents({"office_id": CTX["oid"], "client_uuid": v["client_uuid"]}) == 1
        it = DB.gestao_estoque.find_one({"item_id": CTX["it"]})
        assert it["saldo"] == 17
        mv = list(DB.gestao_mov.find({"office_id": CTX["oid"], "item_id": CTX["it"], "nf.tipo": "Venda PDV"}))
        assert len(mv) == 1 and mv[0]["tipo"] == "saida" and mv[0]["qtd"] == 3
        l = list(DB.gestao_lanc.find({"office_id": CTX["oid"], "origem": "pdv", "venda_id": r["venda_id"]}))
        assert len(l) == 1 and l[0]["valor"] == 25 and l[0]["pago_em"]

    def test_05_crediario_pendente(self):
        if not CTX["cli"]:
            pytest.skip("client create failed")
        r = requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=venda(pag=[{"forma": "crediario", "valor": 10}], client_id=CTX["cli"])).json()
        assert r["total"] == 10, r
        l = DB.gestao_lanc.find_one({"office_id": CTX["oid"], "venda_id": r["venda_id"]})
        assert l["pago_em"] is None and l["client_id"] == CTX["cli"] and l["tipo"] == "receber"

    def test_06_split_pix_dinheiro(self):
        r = requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=venda(pag=[{"forma": "pix", "valor": 4}, {"forma": "dinheiro", "valor": 10}])).json()
        assert r["troco"] == 4, r

    def test_07_same_forma_twice(self):
        # dois pagamentos com a mesma forma (ex.: dois cartões de crédito) devem somar no caixa
        before = requests.get(f"{A}/office/pdv/caixa", headers=CTX["H"]).json()["caixa"]["esperado"]["credito"]
        r = requests.post(f"{A}/office/pdv/vendas", headers=CTX["H"], json=venda(pag=[{"forma": "credito", "valor": 5}, {"forma": "credito", "valor": 5}]))
        assert r.ok, r.text
        after = requests.get(f"{A}/office/pdv/caixa", headers=CTX["H"]).json()["caixa"]["esperado"]["credito"]
        assert after - before == 10, f"esperado.credito subiu {after - before} (deveria 10)"

    def test_08_vendas_dia(self):
        d = requests.get(f"{A}/office/pdv/vendas", headers=CTX["H"]).json()
        assert d["quantidade"] == 4 and d["por_forma"]["dinheiro"] == 31 and d["por_forma"]["pix"] == 4 and d["por_forma"]["crediario"] == 10, d
        assert all("office_id" not in v for v in d["vendas"])

    def test_09_sangria_suprimento_fechar(self):
        H = CTX["H"]
        g = requests.get(f"{A}/office/pdv/caixa", headers=H).json()["caixa"]["dinheiro_gaveta"]
        assert g == 131, g  # 100 + 25 + 6
        assert requests.post(f"{A}/office/pdv/caixa/mov", headers=H, json={"tipo": "sangria", "valor": 500}).json()["detail"]["codigo"] == "PD-04"
        assert requests.post(f"{A}/office/pdv/caixa/mov", headers=H, json={"tipo": "suprimento", "valor": 20}).json()["caixa"]["dinheiro_gaveta"] == 151
        assert requests.post(f"{A}/office/pdv/caixa/mov", headers=H, json={"tipo": "sangria", "valor": 50, "motivo": "TEST"}).json()["caixa"]["dinheiro_gaveta"] == 101
        f = requests.post(f"{A}/office/pdv/caixa/fechar", headers=H, json={"dinheiro": 100, "pix": 4, "cartao": 10}).json()["caixa"]
        assert f["status"] == "fechado" and f["conferencia"]["dinheiro"]["diferenca"] == -1 and f["conferencia"]["pix"]["diferenca"] == 0
        c = requests.get(f"{A}/office/pdv/caixa", headers=H).json()
        assert c["caixa"] is None and c["ultimo"]["caixa_id"] == f["caixa_id"]
        assert requests.post(f"{A}/office/pdv/caixa/fechar", headers=H, json={"dinheiro": 0}).status_code == 409
