# Simulação etapa 2: vale-alimentação (desconto até 20%), PLR (IR tabela própria, limites da lei) e OS com ok do funcionário. Limpa só os dados TEST_ criados.
import sys
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t
sys.path.insert(0, '/app/backend')
import folha as fp

# VA no cálculo
f = {"func_id": "x", "salario": 3000, "va": True, "va_modo": "mensal", "va_valor": 600, "va_desconto_pct": 25}
c = fp.calcular_funcionario(f, {}, "2026-11")
assert dict(c["descontos"]).get("Vale-alimentação (20%)") == 120.0, c["descontos"]  # limitado a 20% de 600
c2 = fp.calcular_funcionario({**f, "va_modo": "diario", "va_valor": 30, "va_desconto_pct": 10}, {"va_dias": 20}, "2026-11")
assert c2["va_valor"] == 600 and c2["va_desconto"] == 60, c2
assert fp.ir_plr(7640.80) == 0 and fp.ir_plr(10000) == 182.77, fp.ir_plr(10000)

uid, em, h = t.mk_user("e2", "empresa")
oid = t.mk_office(h, "TEST_i415 Etapa2", "empresa")
H = {**h, "X-Office-Id": oid}
A = t.API
try:
    e = t.mk_emp(oid)
    f1 = t.mk_func(oid, e, "TEST Ana", salario=3000)
    f2 = t.mk_func(oid, e, "TEST Bia", salario=1000)
    r = requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "percentual", "lucro": 100000, "percentual": 10, "data_pagamento": "2026-03-10"}).json()
    assert r["previa"] and r["total"]["valor"] == 10000 and {l["nome"]: l["valor"] for l in r["linhas"]} == {"TEST Ana": 7500, "TEST Bia": 2500}, r
    ok = requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 5000, "data_pagamento": "2026-03-10", "confirmar": True}).json()
    assert ok["ok"], ok
    assert requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 1000, "data_pagamento": "2026-04-10"}).json()["detail"]["codigo"] == "PL-04"
    r2 = requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "individual", "valores": {f1: 5000}, "data_pagamento": "2026-09-10", "confirmar": True}).json()
    assert r2["linhas"][0]["ir"] == fp.ir_plr(10000) and len(r2["linhas"]) == 1, r2  # soma do ano
    assert requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 100, "data_pagamento": "2026-12-20"}).json()["detail"]["codigo"] == "PL-03"
    hist = requests.get(f"{A}/folha/empresas/{e}/plr?ano=2026", headers=H).json()
    assert len(hist["pagamentos"]) == 2 and hist["restantes"] == 0, hist
    # OS
    o = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Cliente", "descricao": "Instalar", "valor": 300, "func_id": f1}).json()
    assert o["status"] == "aberta" and o["numero"] == 1, o
    assert requests.patch(f"{A}/office/os/{o['os_id']}", headers=H, json={"acao": "liberar"}).json()["detail"]["codigo"] == "OS-02"
    t.DB.servico_os.update_one({"os_id": o["os_id"]}, {"$set": {"status": "realizada", "realizada_em": t.datetime.now(t.timezone.utc)}})
    rel = requests.get(f"{A}/office/os/relatorio", headers=H).json()
    assert rel["aguardando_conferencia"] == 1 and rel["ranking"][0]["nome"] == "TEST Ana", rel
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:  # toque duplo/paralelo: cobra uma vez só
        rs = list(ex.map(lambda _: requests.patch(f"{A}/office/os/{o['os_id']}", headers=H, json={"acao": "liberar"}).json(), range(4)))
    libs = [x for x in rs if x.get("status") == "liberada"]
    assert len(libs) == 1 and t.DB.gestao_lanc.count_documents({"office_id": oid, "origem": "os"}) == 1, rs
    lib = libs[0]
    with ThreadPoolExecutor(4) as ex:
        rp = list(ex.map(lambda _: requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 100, "data_pagamento": "2025-06-10", "confirmar": True}).json(), range(4)))
    assert sum(1 for x in rp if x.get("ok")) == 1 and t.DB.gestao_lanc.count_documents({"office_id": oid, "origem": "plr", "descricao": {"$regex": "^PLR 10/06/2025"}}) == 1, rp
    assert requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 100, "data_pagamento": "2025-12-28"}).json()["detail"]["codigo"] == "PL-04"  # virada do ano conta (10/03/2026)
    assert t.DB.gestao_lanc.find_one({"lanc_id": lib["lanc_id"], "valor": 300, "tipo": "receber"})
    # recibo PLR em PDF
    rr = requests.get(f"{A}/folha/empresas/{e}/plr/2026-03-10/recibo", headers=H)
    assert rr.status_code == 200 and rr.content[:4] == b"%PDF", rr.status_code
    assert requests.get(f"{A}/folha/empresas/{e}/plr/2026-01-01/recibo", headers=H).status_code == 404
    # OS com peças → cobrada no PDV
    it = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Peça", "preco": 50}).json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{it}/mov", headers=H, json={"tipo": "entrada", "qtd": 5})
    u = "TESTuuid" + t.uuid.uuid4().hex[:8]
    o2 = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST C2", "descricao": "Troca", "valor": 100, "func_id": f2, "pecas": [{"item_id": it, "qtd": 2}], "client_uuid": u}).json()
    assert o2["total_pecas"] == 100, o2
    assert requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST C2", "descricao": "Troca", "valor": 100, "func_id": f2, "client_uuid": u}).json()["os_id"] == o2["os_id"]  # offline reenviado
    venda = {"client_uuid": t.uuid.uuid4().hex, "itens": [{"item_id": it, "qtd": 2}], "pagamentos": [{"forma": "pix", "valor": 200}], "os_id": o2["os_id"]}
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 0}).ok
    assert requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda).json()["detail"]["codigo"] == "OS-08"  # sem ok do funcionário
    t.DB.servico_os.update_one({"os_id": o2["os_id"]}, {"$set": {"status": "realizada", "realizada_em": t.datetime.now(t.timezone.utc)}})
    v = requests.post(f"{A}/office/pdv/vendas", headers=H, json=venda).json()
    assert v["total"] == 200 and len(v["itens"]) == 2, v
    assert t.DB.servico_os.find_one({"os_id": o2["os_id"]})["status"] == "faturada"
    assert t.DB.gestao_estoque.find_one({"item_id": it})["saldo"] == 3
    rel = requests.get(f"{A}/office/os/relatorio", headers=H).json()
    assert rel["faturado_total"] == 500, rel  # OS1 300 liberada + OS2 200 no caixa
    print("etapa2 ok")
finally:
    for col in ("servico_os", "gestao_lanc", "folha_eventos", "folha_funcionarios", "folha_empresas", "gestao_estoque", "gestao_mov", "pdv_caixas", "pdv_vendas"):
        t.DB[col].delete_many({"office_id": oid})
    t.DB.pdv_seq.delete_one({"_id": f"os:{oid}"})
    t.DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^(plr|pdv):{oid}:"}})
    t.DB.pdv_seq.delete_one({"_id": oid})
    t.DB.subscriptions.delete_one({"office_id": oid, "TEST_i415": True})
    t.DB.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_"}})
    t.DB.users.delete_one({"user_id": uid})
