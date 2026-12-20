# Iter418: OS com peças + cobrança no PDV, relatório por mês (faturado por funcionário), recibo da PLR em PDF/WhatsApp. Limpa só o escritório TEST_ criado.
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import pytest
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

A = t.API
MES = datetime.now().strftime("%Y-%m")


@pytest.fixture(scope="module")
def env():
    uid, em, h = t.mk_user("i418", "empresa")
    oid = t.mk_office(h, "TEST_i418 OS PDV", "empresa")
    H = {**h, "X-Office-Id": oid}
    e = t.mk_emp(oid)
    f1 = t.mk_func(oid, e, "TEST Caio", salario=3000)
    f2 = t.mk_func(oid, e, "TEST Duda", salario=2000)
    it = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Peça 418", "preco": 40}).json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{it}/mov", headers=H, json={"tipo": "entrada", "qtd": 20})
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 0}).ok
    yield {"H": H, "h": h, "oid": oid, "e": e, "f1": f1, "f2": f2, "it": it}
    for col in ("servico_os", "gestao_lanc", "folha_eventos", "folha_funcionarios", "folha_empresas", "gestao_estoque", "gestao_mov", "pdv_caixas", "pdv_vendas", "folha_links"):
        t.DB[col].delete_many({"office_id": oid})
    for k in (f"os:{oid}", oid):
        t.DB.pdv_seq.delete_one({"_id": k})
    t.DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^(plr|pdv):{oid}:"}})
    t.DB.subscriptions.delete_one({"office_id": oid, "TEST_i415": True})
    t.DB.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_"}})
    t.DB.users.delete_one({"user_id": uid})


def _os(env, fid, valor=100, pecas=None, uuid_=None):
    r = requests.post(f"{A}/office/os", headers=env["H"], json={"cliente": "TEST Cli", "descricao": "Serviço teste", "valor": valor, "func_id": fid, "pecas": pecas or [], **({"client_uuid": uuid_} if uuid_ else {})})
    assert r.status_code == 200, r.text
    return r.json()


def _feita(os_id):
    t.DB.servico_os.update_one({"os_id": os_id}, {"$set": {"status": "realizada", "realizada_em": datetime.now(timezone.utc)}})


# OS com peças: preço do catálogo, total_pecas e idempotência
def test_os_pecas_preco_catalogo_e_idempotente(env):
    u = uuid.uuid4().hex
    o = _os(env, env["f1"], 100, [{"item_id": env["it"], "qtd": 3}], u)
    assert o["pecas"][0]["preco"] == 40 and o["total_pecas"] == 120 and o["status"] == "aberta"
    assert _os(env, env["f1"], 999, [], u)["os_id"] == o["os_id"]
    assert t.DB.servico_os.count_documents({"office_id": env["oid"], "client_uuid": u}) == 1


def test_os_peca_inexistente_404(env):
    r = requests.post(f"{A}/office/os", headers=env["H"], json={"cliente": "TEST X", "descricao": "xx", "valor": 1, "func_id": env["f1"], "pecas": [{"item_id": "nao_existe", "qtd": 1}]})
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PD-06"


# Liberar: cobra serviço+peças e baixa estoque com nf.tipo OS
def test_liberar_cobra_pecas_e_baixa_estoque(env):
    o = _os(env, env["f1"], 100, [{"item_id": env["it"], "qtd": 2}])
    _feita(o["os_id"])
    r = requests.patch(f"{A}/office/os/{o['os_id']}", headers=env["H"], json={"acao": "liberar"}).json()
    assert r["status"] == "liberada" and r["valor_cobrado"] == 180
    mov = t.DB.gestao_mov.find_one({"office_id": env["oid"], "nf.os_id": o["os_id"]})
    assert mov and mov["tipo"] == "saida" and mov["nf"]["tipo"] == "OS" and mov["qtd"] == 2
    lanc = t.DB.gestao_lanc.find_one({"office_id": env["oid"], "origem": "os", "os_id": o["os_id"]}) or t.DB.gestao_lanc.find_one({"office_id": env["oid"], "origem": "os", "ref.os_id": o["os_id"]})
    assert t.DB.gestao_lanc.count_documents({"office_id": env["oid"], "origem": "os"}) >= 1


# PDV com OS: 409 sem ok; linha de serviço sem estoque; OS faturada; não cobra duas vezes
def test_pdv_os_fluxo(env):
    o = _os(env, env["f2"], 150, [{"item_id": env["it"], "qtd": 1}])
    venda = {"client_uuid": uuid.uuid4().hex, "itens": [{"item_id": env["it"], "qtd": 1}], "pagamentos": [{"forma": "pix", "valor": 190}], "os_id": o["os_id"]}
    r = requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json=venda)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-08"
    _feita(o["os_id"])
    v = requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json=venda).json()
    assert v["total"] == 190, v
    sv = [i for i in v["itens"] if i["item_id"] is None]
    assert len(sv) == 1 and sv[0]["subtotal"] == 150
    db_o = t.DB.servico_os.find_one({"os_id": o["os_id"]})
    assert db_o["status"] == "faturada" and db_o["venda_id"] == v["venda_id"]
    r2 = requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json={**venda, "client_uuid": uuid.uuid4().hex})
    assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "OS-08"
    # mesmo client_uuid: devolve a mesma venda
    assert requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json=venda).json().get("repetida") is True
    env["os_faturada"] = o["os_id"]


def test_pdv_venda_vazia_422(env):
    r = requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json={"client_uuid": uuid.uuid4().hex, "itens": [], "pagamentos": [{"forma": "pix", "valor": 1}]})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PD-12"


# Corrida: duas vendas (códigos diferentes) da mesma OS ao mesmo tempo -> só uma cobra
def test_pdv_os_corrida_duas_vendas(env):
    o = _os(env, env["f1"], 70)
    _feita(o["os_id"])
    def vend(_):
        return requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json={"client_uuid": uuid.uuid4().hex, "itens": [], "pagamentos": [{"forma": "pix", "valor": 70}], "os_id": o["os_id"]}).status_code
    with ThreadPoolExecutor(4) as ex:
        sts = list(ex.map(vend, range(4)))
    n = t.DB.pdv_vendas.count_documents({"office_id": env["oid"], "itens.nome": {"$regex": f"^Serviço OS nº {o['numero']}:"}})
    assert n == 1, f"OS cobrada {n}x no caixa; status={sts}"


# Corrida: liberar no Financeiro e cobrar no PDV ao mesmo tempo -> só uma cobrança
def test_liberar_vs_pdv_corrida(env):
    o = _os(env, env["f1"], 55)
    _feita(o["os_id"])
    def lib(_):
        return requests.patch(f"{A}/office/os/{o['os_id']}", headers=env["H"], json={"acao": "liberar"}).status_code
    def vend(_):
        return requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json={"client_uuid": uuid.uuid4().hex, "itens": [], "pagamentos": [{"forma": "pix", "valor": 55}], "os_id": o["os_id"]}).status_code
    with ThreadPoolExecutor(4) as ex:
        fs = [ex.submit(lib, 0), ex.submit(vend, 0), ex.submit(lib, 0), ex.submit(vend, 0)]
        sts = [f.result() for f in fs]
    vendas = t.DB.pdv_vendas.count_documents({"office_id": env["oid"], "itens.nome": {"$regex": f"^Serviço OS nº {o['numero']}:"}})
    lancs = t.DB.gestao_lanc.count_documents({"office_id": env["oid"], "origem": "os", "descricao": {"$regex": f"^OS nº {o['numero']} "}})
    assert vendas + lancs == 1, f"cobrada {vendas} no PDV + {lancs} no Financeiro; status={sts}"


# Relatório por mês: faturado por funcionário e total
def test_relatorio_mes(env):
    rel = requests.get(f"{A}/office/os/relatorio?mes={MES}", headers=env["H"]).json()
    assert rel["mes"] == MES
    rk = {r["func_id"]: r for r in rel["ranking"]}
    assert rk[env["f2"]]["faturado"] == 190, rk
    assert rel["faturado_total"] == round(sum(r["faturado"] for r in rel["ranking"]), 2)
    vazio = requests.get(f"{A}/office/os/relatorio?mes=2020-01", headers=env["H"]).json()
    assert vazio["ranking"] == [] and vazio["faturado_total"] == 0
    assert requests.get(f"{A}/office/os/relatorio?mes=2026-1", headers=env["H"]).status_code == 422


# Recibo PLR: PDF, ?fid, ?token, 404 PL-07, enviar FC-01 e link público
def test_plr_recibo_e_envio(env):
    H, e = env["H"], env["e"]
    ok = requests.post(f"{A}/folha/empresas/{e}/plr", headers=H, json={"modo": "igual", "valor": 1000, "data_pagamento": "2026-03-10", "confirmar": True}).json()
    assert ok.get("ok"), ok
    r = requests.get(f"{A}/folha/empresas/{e}/plr/2026-03-10/recibo", headers=H)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    rf = requests.get(f"{A}/folha/empresas/{e}/plr/2026-03-10/recibo?fid={env['f1']}", headers=H)
    assert rf.status_code == 200 and rf.content[:4] == b"%PDF" and len(rf.content) < len(r.content)
    tok = H["Authorization"].split(" ")[1]
    rt = requests.get(f"{A}/folha/empresas/{e}/plr/2026-03-10/recibo", params={"token": tok, "office_id": env["oid"]})
    assert rt.status_code == 200 and rt.content[:4] == b"%PDF", rt.text[:200]
    r404 = requests.get(f"{A}/folha/empresas/{e}/plr/2026-02-01/recibo", headers=H)
    assert r404.status_code == 404 and r404.json()["detail"]["codigo"] == "PL-07"
    rw = requests.post(f"{A}/folha/empresas/{e}/plr/2026-03-10/enviar", headers=H)
    assert rw.status_code == 409 and rw.json()["detail"]["codigo"] == "FC-01"
    lk = uuid.uuid4().hex
    t.DB.folha_links.insert_one({"token": lk, "office_id": env["oid"], "empresa_id": e, "competencia": "2026-03-10", "tipo": "plr", "func_id": env["f1"],
                                 "expira": datetime(2099, 1, 1, tzinfo=timezone.utc), "criado_em": datetime.now(timezone.utc)})
    rp = requests.get(f"{A}/folha/doc/{lk}")
    assert rp.status_code == 200 and rp.content[:4] == b"%PDF"
    assert requests.get(f"{A}/folha/empresas/{e}/plr/2026-03-10/recibo").status_code in (401, 403)


# OS já paga no caixa não pode ser cancelada
def test_cancelar_os_faturada_bloqueado(env):
    oid_ = env.get("os_faturada")
    if not oid_:
        pytest.skip("sem OS faturada")
    r = requests.patch(f"{A}/office/os/{oid_}", headers=env["H"], json={"acao": "cancelar"})
    assert r.status_code == 409, f"OS faturada foi cancelada: {r.status_code} {r.text[:200]}"
