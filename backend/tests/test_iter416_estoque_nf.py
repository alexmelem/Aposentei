# Iter416: estoque por NF — entrada pelo XML da NF-e do fornecedor, histórico de movimentos e saída/estorno pela NF-e emitida (helpers, sem ACBr real)
import asyncio, os, sys, uuid
from datetime import date, timedelta
import pytest, requests

sys.path.insert(0, '/app/backend/tests')
sys.path.insert(0, '/app/backend')
import test_iter415_presenca_convite as t  # mk_user / mk_office / DB / API

API, DB = t.API, t.DB
CNPJ_F = "11222333000181"
S = {"users": [], "offices": [], "docs": []}


def nfe_xml(numero, itens, chave=None, emissao="2026-12-01T10:00:00-03:00", venc="2027-01-15", cnpj=CNPJ_F, nome="TEST_Fornecedor 416", total=None):
    chave = chave or ("35" + uuid.uuid4().hex[:20].upper().replace("A", "1") + "0" * 22)[:44]
    dets = "".join(f'<det nItem="{n+1}"><prod><cProd>{c}</cProd><xProd>{d}</xProd><NCM>12345678</NCM><CFOP>5102</CFOP><uCom>{u}</uCom><qCom>{q}</qCom><vUnCom>{v}</vUnCom></prod></det>'
                   for n, (c, d, u, q, v) in enumerate(itens))
    tot = total if total is not None else round(sum(q * v for _, _, _, q, v in itens), 2)
    ide = f"<ide><natOp>VENDA</natOp><nNF>{numero}</nNF>" + (f"<dhEmi>{emissao}</dhEmi>" if emissao else "") + "</ide>"
    cobr = f"<cobr><dup><nDup>001</nDup><dVenc>{venc}</dVenc><vDup>{tot}</vDup></dup></cobr>" if venc else ""
    return (f'<?xml version="1.0" encoding="UTF-8"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{chave}" versao="4.00">{ide}'
            f'<emit><CNPJ>{cnpj}</CNPJ><xNome>{nome}</xNome></emit>{dets}<total><ICMSTot><vNF>{tot}</vNF></ICMSTot></total>{cobr}</infNFe></NFe></nfeProc>'), chave


def _user_office(kind):
    uid, em, h = t.mk_user(f"i416{kind[:3]}", kind)
    S["users"].append(uid)
    oid = t.mk_office(h, f"TEST_i416 {kind}", kind)
    S["offices"].append(oid)
    return uid, em, h, oid


@pytest.fixture(scope="module")
def env():
    uid, em, h, oid = _user_office("empresa")
    yield {"h": h, "oid": oid, "uid": uid}
    for o in S["offices"]:
        for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "gestao_notas_rec", "office_members", "office_invites", "acesso_espaco_log"):
            DB[col].delete_many({"office_id": o})
        DB.acbr_docs.delete_many({"office_id": o, "id": {"$in": S["docs"]}})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"] + t.S["users"]}})


def post_xml(h, xml, **kw):
    return requests.post(f"{API}/office/gestao/notas-recebidas/xml", headers=h, json={"xml": xml, **kw}, timeout=30)


def mk_item(h, nome, **kw):
    r = requests.post(f"{API}/office/gestao/estoque", headers=h, json={"nome": nome, **kw}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["item_id"]


def item(oid, iid):
    return DB.gestao_estoque.find_one({"office_id": oid, "item_id": iid}, {"_id": 0})


class TestXmlEntrada:
    def test_preview_and_confirm_full_flow(self, env):
        h, oid = env["h"], env["oid"]
        a = mk_item(h, "TEST_Parafuso Sextavado", custo=1.0)
        b = mk_item(h, "TEST_Arruela Lisa")
        xml, chave = nfe_xml("1001", [(a, "Parafuso qualquer nome", "UN", 10, 2.5), ("F-ARR", "test_arruela   lisa!", "CX", 4, 3.0),
                                      ("F-NOVO", "TEST_Porca Nova", "PC", 7, 1.2), ("F-IGN", "TEST_Brinde", "UN", 1, 0.5)])
        r = post_xml(h, xml)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["nota"]["chave"] == chave and d["nota"]["numero"] == "1001" and d["nota"]["emissao"] == "2026-12-01"
        assert d["nota"]["emitente"] == {"nome": "TEST_Fornecedor 416", "documento": CNPJ_F} and d["nota"]["vencimento"] == "2027-01-15"
        assert d["nota"]["total"] == pytest.approx(25 + 12 + 8.4 + 0.5)
        sug = [i["sugestao"] for i in d["itens"]]
        assert sug == [a, b, "novo", "novo"], sug
        assert d["itens"][0]["sugestao_nome"] == "TEST_Parafuso Sextavado"
        assert not DB.gestao_notas_rec.find_one({"office_id": oid, "chave": chave}), "preview must not persist"
        r = post_xml(h, xml, confirmar=True, vinculos={"3": "ignorar"})
        assert r.status_code == 200, r.text
        c = r.json()
        assert c["ok"] and c["entradas"] == 3
        nr = DB.gestao_notas_rec.find_one({"office_id": oid, "nr_id": c["nr_id"]})
        assert nr["chave"] == chave and nr["numero"] == "1001" and nr["vencimento"] == "2027-01-15" and nr["fornecedor_doc"] == CNPJ_F
        lc = DB.gestao_lanc.find_one({"office_id": oid, "lanc_id": c["lanc_id"]})
        assert lc["tipo"] == "pagar" and lc["vencimento"] == "2027-01-15" and lc["valor"] == pytest.approx(45.9) and lc["origem"] == "nota_recebida"
        ia, ib = item(oid, a), item(oid, b)
        assert ia["saldo"] == 10 and ia["custo"] == 2.5 and f"{CNPJ_F}:{a}" in ia["forn_cods"]
        assert ib["saldo"] == 4 and ib["custo"] == 3.0 and f"{CNPJ_F}:F-ARR" in ib["forn_cods"]
        novos = list(DB.gestao_estoque.find({"office_id": oid, "nome": "TEST_Porca Nova"}))
        assert len(novos) == 1 and novos[0]["saldo"] == 7 and novos[0]["unidade"] == "pc" and novos[0]["custo"] == 1.2 and novos[0]["ncm"] == "12345678"
        assert not DB.gestao_estoque.find_one({"office_id": oid, "nome": "TEST_Brinde"}), "ignorar must skip"
        env.update(a=a, b=b, novo=novos[0]["item_id"], xml1=xml)

    def test_resend_same_xml_409(self, env):
        r = post_xml(env["h"], env["xml1"])
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "GE-02", r.text
        r = post_xml(env["h"], env["xml1"], confirmar=True)
        assert r.status_code == 409

    def test_second_xml_same_supplier_automatches_forn_cods(self, env):
        xml, _ = nfe_xml("1002", [("F-ARR", "Outro nome qualquer", "CX", 2, 3.5), ("F-NOVO", "Nome diferente porca", "PC", 3, 1.3)], venc=None)
        d = post_xml(env["h"], xml).json()
        assert [i["sugestao"] for i in d["itens"]] == [env["b"], env["novo"]], d
        c = post_xml(env["h"], xml, confirmar=True).json()
        assert c["entradas"] == 2
        assert item(env["oid"], env["b"])["saldo"] == 6 and item(env["oid"], env["novo"])["saldo"] == 10
        lc = DB.gestao_lanc.find_one({"office_id": env["oid"], "lanc_id": c["lanc_id"]})
        assert lc["vencimento"] == (date(2026, 12, 1) + timedelta(days=30)).isoformat()

    def test_other_supplier_code_does_not_match(self, env):
        xml, _ = nfe_xml("1003", [("F-ARR", "Sem match", "UN", 1, 1)], cnpj="99888777000166", nome="TEST_Outro Forn")
        d = post_xml(env["h"], xml).json()
        assert d["itens"][0]["sugestao"] == "novo"

    def test_explicit_vinculo_and_body_vencimento(self, env):
        xml, _ = nfe_xml("1004", [("ZZ-1", "Sem match algum", "UN", 5, 2)], venc=None)
        c = post_xml(env["h"], xml, confirmar=True, vinculos={"0": env["a"]}, vencimento="2027-02-10").json()
        assert c["entradas"] == 1 and item(env["oid"], env["a"])["saldo"] == 15
        assert DB.gestao_lanc.find_one({"lanc_id": c["lanc_id"]})["vencimento"] == "2027-02-10"

    def test_invalid_xml_422(self, env):
        for bad in ("<isto nao e xml valido <<<>", "<root><foo>sem nfe</foo></root>"):
            r = post_xml(env["h"], bad)
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "GE-04", r.text
        xml, _ = nfe_xml("", [("A", "B", "UN", 1, 1)])
        r = post_xml(env["h"], xml)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "GE-05", r.text

    def test_non_numeric_qty_422(self, env):
        xml, _ = nfe_xml("1005", [("A", "B", "UN", 1, 1)])
        r = post_xml(env["h"], xml.replace("<qCom>1</qCom>", "<qCom>abc</qCom>"))
        assert r.status_code == 422, r.text

    def test_no_emissao_no_venc_confirm(self, env):
        xml, _ = nfe_xml("1006", [("NOEMI", "TEST_Sem emissao", "UN", 1, 1)], emissao=None, venc=None)
        r = post_xml(env["h"], xml, confirmar=True)
        assert r.status_code in (200, 422), f"{r.status_code} {r.text[:200]}"

    def test_movs_history(self, env):
        r = requests.get(f"{API}/office/gestao/estoque/{env['a']}/movs", headers=env["h"], timeout=30)
        assert r.status_code == 200
        m = r.json()["movs"]
        assert len(m) == 2 and all("_id" not in x and "office_id" not in x for x in m)
        assert m[0]["tipo"] == "entrada" and m[0]["qtd"] == 5 and m[0]["nf"]["numero"] == "1004"
        assert m[1]["nf"] == {**m[1]["nf"], "tipo": "NF de entrada", "numero": "1001", "fornecedor": "TEST_Fornecedor 416"}
        import re
        assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", m[0]["em"])


class TestPermissions:
    def test_non_empresa_403(self, env):
        _, _, h, _ = _user_office("escritorio")
        xml, _ = nfe_xml("2001", [("A", "B", "UN", 1, 1)])
        r = post_xml(h, xml)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "GE-01", r.text
        r = requests.get(f"{API}/office/gestao/estoque/x/movs", headers=h, timeout=30)
        assert r.status_code == 403

    def test_apoio_blocked(self, env):
        uid, em, ha = t.mk_user("i416apo", "empresa")
        S["users"].append(uid)
        inv = requests.post(f"{API}/office/invites", headers=env["h"], json={"email": em, "role": "apoio"}, timeout=30)
        if inv.status_code != 200:
            pytest.skip(f"invite failed {inv.status_code} {inv.text[:100]}")
        acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers=ha, timeout=30)
        assert acc.status_code == 200, acc.text
        xml, _ = nfe_xml("2002", [("A", "B", "UN", 1, 1)])
        r = post_xml(ha, xml)
        assert r.status_code == 403, r.text
        assert not DB.gestao_notas_rec.find_one({"office_id": env["oid"], "numero": "2002"})

    def test_movs_other_office_isolated(self, env):
        _, _, h2, _ = _user_office("empresa")
        r = requests.get(f"{API}/office/gestao/estoque/{env['a']}/movs", headers=h2, timeout=30)
        assert r.status_code == 200 and r.json()["movs"] == []


class TestSaidaEstornoHelpers:
    def test_helpers(self, env):
        import server  # noqa
        oid = env["oid"]
        off = DB.offices.find_one({"office_id": oid}, {"_id": 0})
        ctx = {"office_id": oid, "user_id": env["uid"], "office": off, "role": "proprietario"}
        c = mk_item(env["h"], "TEST_Saida Por Nome")
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        S["docs"].append(did)
        DB.acbr_docs.insert_one({"office_id": oid, "id": did, "tipo": "nfe", "op": "post:/nfe", "numero": 77})
        itens = [{"codigo": env["a"], "descricao": "x", "quantidade": 3}, {"codigo": "", "descricao": "test_saida por  nome", "quantidade": 2},
                 {"codigo": "", "descricao": "Inexistente", "quantidade": 1}]
        loop = asyncio.new_event_loop()
        try:
            run = loop.run_until_complete
            sa0 = item(oid, env["a"])["saldo"]
            assert run(server._est_saida_nfe(ctx, did, 55, 77, itens)) == 2
            assert run(server._est_saida_nfe(ctx, did, 55, 77, itens)) == 0  # idempotente
            assert item(oid, env["a"])["saldo"] == sa0 - 3 and item(oid, c)["saldo"] == -2  # pode ficar negativo
            doc = DB.acbr_docs.find_one({"office_id": oid, "id": did})
            assert doc["estoque_baixado"] is True and len(doc["estoque_baixas"]) == 2
            mv = DB.gestao_mov.find_one({"office_id": oid, "item_id": c, "tipo": "saida"})
            assert mv["nf"]["tipo"] == "NF-e" and mv["nf"]["numero"] == "77"
            run(server._est_estorno_nfe(ctx, did))
            run(server._est_estorno_nfe(ctx, did))  # uma vez só
            assert item(oid, env["a"])["saldo"] == sa0 and item(oid, c)["saldo"] == 0
            assert DB.acbr_docs.find_one({"office_id": oid, "id": did})["estoque_estornado"] is True
            assert DB.gestao_mov.count_documents({"office_id": oid, "item_id": c, "nf.tipo": "Cancelamento"}) == 1
            # NFC-e + escritório não-empresa
            d2 = f"TEST_doc_{uuid.uuid4().hex[:8]}"
            S["docs"].append(d2)
            DB.acbr_docs.insert_one({"office_id": oid, "id": d2, "numero": 5})
            assert run(server._est_saida_nfe(ctx, d2, 65, 5, [{"codigo": c, "quantidade": 1}])) == 1
            assert DB.gestao_mov.find_one({"office_id": oid, "item_id": c, "nf.doc_id": d2})["nf"]["tipo"] == "NFC-e"
            assert run(server._est_saida_nfe({**ctx, "office": {**off, "kind": "escritorio"}}, d2 + "x", 55, 1, itens)) == 0
            # estorno sem baixa anterior não faz nada
            d3 = f"TEST_doc_{uuid.uuid4().hex[:8]}"
            S["docs"].append(d3)
            DB.acbr_docs.insert_one({"office_id": oid, "id": d3})
            run(server._est_estorno_nfe(ctx, d3))
            assert not DB.acbr_docs.find_one({"office_id": oid, "id": d3}).get("estoque_estornado")
        finally:
            loop.close()
