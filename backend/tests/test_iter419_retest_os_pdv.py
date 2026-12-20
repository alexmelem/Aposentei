# Iter419 retest: PDV concurrent OS claim (OS-08), cancel faturada (OS-05), servico_os unique index, faturado = OS valor + peças, concurrent OS create idempotency.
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
    uid, em, h = t.mk_user("i419", "empresa")
    oid = t.mk_office(h, "TEST_i419 OS PDV", "empresa")
    H = {**h, "X-Office-Id": oid}
    e = t.mk_emp(oid)
    f1 = t.mk_func(oid, e, "TEST Eva", salario=3000)
    it = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Peça 419", "preco": 40}).json()["item_id"]
    it2 = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Extra 419", "preco": 15}).json()["item_id"]
    for i in (it, it2):
        requests.post(f"{A}/office/gestao/estoque/{i}/mov", headers=H, json={"tipo": "entrada", "qtd": 20})
    assert requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 0}).ok
    yield {"H": H, "oid": oid, "f1": f1, "it": it, "it2": it2}
    for col in ("servico_os", "gestao_lanc", "folha_eventos", "folha_funcionarios", "folha_empresas", "gestao_estoque", "gestao_mov", "pdv_caixas", "pdv_vendas", "folha_links"):
        t.DB[col].delete_many({"office_id": oid})
    for k in (f"os:{oid}", oid):
        t.DB.pdv_seq.delete_one({"_id": k})
    t.DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^(plr|pdv):{oid}:"}})
    t.DB.subscriptions.delete_one({"office_id": oid, "TEST_i415": True})
    t.DB.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_"}})
    t.DB.users.delete_one({"user_id": uid})


def _os(env, valor=100, pecas=None, uuid_=None):
    r = requests.post(f"{A}/office/os", headers=env["H"], json={"cliente": "TEST Cli", "descricao": "Serviço teste", "valor": valor, "func_id": env["f1"], "pecas": pecas or [], **({"client_uuid": uuid_} if uuid_ else {})})
    assert r.status_code == 200, r.text
    return r.json()


def _feita(os_id):
    t.DB.servico_os.update_one({"os_id": os_id}, {"$set": {"status": "realizada", "realizada_em": datetime.now(timezone.utc)}})


def _saldo(env, item):
    return t.DB.gestao_estoque.find_one({"office_id": env["oid"], "item_id": item})["saldo"]


def _venda(env, os_id, pecas_qtd=2, extra=0, desconto=0):
    itens = [{"item_id": env["it"], "qtd": pecas_qtd}] + ([{"item_id": env["it2"], "qtd": extra}] if extra else [])
    return requests.post(f"{A}/office/pdv/vendas", headers=env["H"], json={"client_uuid": uuid.uuid4().hex, "itens": itens, "desconto": desconto,
                                                                           "pagamentos": [{"forma": "dinheiro", "valor": 1000}], "os_id": os_id})


# HIGH 1: 8 caixas cobrando a mesma OS ao mesmo tempo -> só 1 venda, demais 409 OS-08, estoque baixa 1x, OS faturada
def test_concorrencia_mesma_os(env):
    o = _os(env, 100, [{"item_id": env["it"], "qtd": 2}])
    _feita(o["os_id"])
    antes = _saldo(env, env["it"])
    with ThreadPoolExecutor(8) as ex:
        rs = list(ex.map(lambda _: _venda(env, o["os_id"]), range(8)))
    ok = [r for r in rs if r.status_code == 200]
    rest = [r for r in rs if r.status_code != 200]
    assert len(ok) == 1, [r.status_code for r in rs]
    assert all(r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-08" for r in rest), [r.text for r in rest]
    assert _saldo(env, env["it"]) == antes - 2
    assert t.DB.pdv_vendas.count_documents({"office_id": env["oid"], "itens.nome": {"$regex": f"OS nº {o['numero']}:"}}) == 1
    s = t.DB.servico_os.find_one({"os_id": o["os_id"]})
    assert s["status"] == "faturada" and s["venda_id"] == ok[0].json()["venda_id"]
    env["os_fat"] = o


# minor: cancelar OS faturada -> 409 OS-05
def test_cancelar_faturada_os05(env):
    o = env["os_fat"]
    r = requests.patch(f"{A}/office/os/{o['os_id']}", headers=env["H"], json={"acao": "cancelar"})
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-05", r.text
    assert t.DB.servico_os.find_one({"os_id": o["os_id"]})["status"] == "faturada"


# minor: índice único parcial (office_id, client_uuid)
def test_indice_unico_client_uuid():
    idx = [i for i in t.DB.servico_os.index_information().values() if [k for k, _ in i["key"]] == ["office_id", "client_uuid"]]
    assert idx and idx[0].get("unique") and idx[0].get("partialFilterExpression"), idx


# minor: criar a mesma OS (mesmo client_uuid) 6x ao mesmo tempo -> 1 registro
def test_os_criar_concorrente_idempotente(env):
    u = uuid.uuid4().hex
    with ThreadPoolExecutor(6) as ex:
        rs = list(ex.map(lambda _: requests.post(f"{A}/office/os", headers=env["H"], json={"cliente": "TEST Cli", "descricao": "Conc", "valor": 10, "func_id": env["f1"], "client_uuid": u}), range(6)))
    assert all(r.status_code == 200 for r in rs), [(r.status_code, r.text[:120]) for r in rs]
    assert len({r.json()["os_id"] for r in rs}) == 1
    assert t.DB.servico_os.count_documents({"office_id": env["oid"], "client_uuid": u}) == 1


# minor: faturado da OS cobrada no PDV = valor + peças (não a venda inteira com extras/desconto)
def test_relatorio_faturado_os_pdv(env):
    o = _os(env, 50, [{"item_id": env["it"], "qtd": 1}])  # 50 + 40 = 90
    _feita(o["os_id"])
    r = _venda(env, o["os_id"], pecas_qtd=1, extra=3, desconto=5)  # venda: 50+40+45-5 = 130
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 130
    rel = requests.get(f"{A}/office/os/relatorio?mes={MES}", headers=env["H"]).json()
    rk = {x["func_id"]: x for x in rel["ranking"]}[env["f1"]]
    # os_fat (100 + 80 = 180) + esta (90)
    assert rk["faturado"] == 270, rk
    assert rel["faturado_total"] == 270


# OS já faturada não pode ser vendida de novo (OS-08) e venda repetida pelo mesmo client_uuid não duplica
def test_os_faturada_revenda_os08(env):
    r = _venda(env, env["os_fat"]["os_id"])
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-08"
