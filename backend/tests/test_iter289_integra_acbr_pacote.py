"""Iter289: catálogo completo do Integra Contador (117 serviços, Declarar exige confirmar), console ACBr (217 operações e travas AC-01..AC-06, apoio 403),
créditos extras ligados ao pacote comprado (FISCAL-03, débito em credit_usos_extra, sem linha de excedente) e pacote com validade de 12 meses.
Nada chama a ACBr nem o Serpro de verdade: todas as travas testadas acontecem antes da chamada externa."""
import asyncio
import datetime as dt
import os
import sys
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

MES = None


def _det(r):
    d = r.json().get("detail")
    return d.get("codigo") if isinstance(d, dict) else d


@pytest.fixture(scope="module")
def cont():
    uid, tok = seed.criar_usuario("TEST_ Iter289 contabil")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": "TEST_ Iter289 contabil", "kind": "contabil"}, headers=h)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    vid = f"TEST_vinc_{uuid.uuid4().hex[:8]}"
    seed.db.integra_vinculados.insert_one({"vinc_id": vid, "office_id": oid, "nome": "TEST_ Cliente", "documento": "11222333000181", "removido_em": None, "criado_em": dt.datetime.utcnow()})
    yield {"uid": uid, "h": h, "oid": oid, "vid": vid}
    for c in ("integra_vinculados", "acbr_docs", "credit_usos_extra", "franquia_mes", "credit_grants", "subscriptions", "invoice_lines"):
        seed.db[c].delete_many({"office_id": oid})
    seed.apagar(uid, [oid])


# ---- Integra Contador: catálogo completo
def test_ic_catalogo_117(cont):
    r = requests.get(f"{API}/office/integra-contador", headers=cont["h"])
    assert r.status_code == 200, r.text
    sv = r.json()["servicos"]
    assert len(sv) == 117, len(sv)
    tipos = {x["tipo"] for x in sv}
    assert "Declarar" in tipos
    livres = [x for x in sv if x.get("livre")]
    assert len(livres) >= 90
    assert not any("AUTENTICAPROCURADOR" in str(x.get("idServico", "")) for x in sv)


def test_ic_declarar_sem_confirmar_409(cont):
    r = requests.post(f"{API}/office/integra-contador/vinculados/{cont['vid']}/chamar", json={"servico": "transdeclaracao11", "dados": {}}, headers=cont["h"])
    assert r.status_code == 409 and _det(r) == "IC-09", r.text


def test_ic_servico_invalido_400(cont):
    r = requests.post(f"{API}/office/integra-contador/vinculados/{cont['vid']}/chamar", json={"servico": "nao_existe"}, headers=cont["h"])
    assert r.status_code == 400 and _det(r) == "IC-04", r.text


# ---- ACBr: catálogo e travas
def test_acbr_operacoes_217(cont):
    r = requests.get(f"{API}/office/acbr/operacoes", headers=cont["h"])
    assert r.status_code == 200, r.text
    ops = r.json()["operacoes"]
    assert len(ops) == 217
    grupos = {o["grupo"] for o in ops}
    assert not ({"Conta", "Debug", "Email"} & grupos), grupos
    assert not any(o["caminho"] == "/empresas" or (o["caminho"] == "/empresas/{cpf_cnpj}" and o["metodo"] == "DELETE") for o in ops)  # lista/cria/apaga empresa fora
    assert any(o["id"] == "post:/nfe" and o["emissao"] for o in ops)


def _ex(cont, **b):
    return requests.post(f"{API}/office/acbr/executar", json=b, headers=cont["h"])


def test_acbr_op_inexistente_404(cont):
    r = _ex(cont, op="get:/nada")
    assert r.status_code == 404 and _det(r) == "AC-01", r.text


def test_acbr_nao_get_sem_confirmar_409(cont):
    r = _ex(cont, op="post:/nfe", corpo={"infNFe": {"emit": {"CNPJ": "11222333000181"}}})
    assert r.status_code == 409 and _det(r) == "AC-02", r.text


def test_acbr_id_de_outro_espaco_404(cont):
    r = _ex(cont, op="get:/nfe/{id}", params={"id": "doc_de_outro_espaco_123"})
    assert r.status_code == 404 and _det(r) == "AC-04", r.text


def test_acbr_emissao_emitente_alheio_403(cont):
    r = _ex(cont, op="post:/nfe", confirmar=True, corpo={"infNFe": {"emit": {"CNPJ": "11222333000181"}}})
    assert r.status_code == 403 and _det(r) == "AC-06", r.text


def test_acbr_emissao_sem_emitente_403(cont):
    r = _ex(cont, op="post:/nfe", confirmar=True, corpo={"qualquer": 1})
    assert r.status_code == 403 and _det(r) == "AC-06", r.text


def test_acbr_corpo_cpf_cnpj_alheio_403(cont):
    r = _ex(cont, op="post:/distribuicao/nfe", confirmar=True, corpo={"cpf_cnpj": "11222333000181", "ambiente": "homologacao"})
    assert r.status_code == 403 and _det(r) == "AC-06", r.text


def test_acbr_cpf_cnpj_sem_cnpj_422(cont):
    ops = requests.get(f"{API}/office/acbr/operacoes", headers=cont["h"]).json()["operacoes"]
    op = next(o for o in ops if o["metodo"] == "GET" and any(p["nome"] == "cpf_cnpj" for p in o["params"]))
    r = _ex(cont, op=op["id"])
    assert r.status_code == 422 and _det(r) == "AC-03", (op["id"], r.text)


def test_acbr_apoio_403(cont):
    seed.db.office_members.update_one({"office_id": cont["oid"], "user_id": cont["uid"]}, {"$set": {"role": "apoio"}})
    try:
        r = _ex(cont, op="get:/cep/{Cep}", params={"Cep": "01001000"})
        assert r.status_code == 403, r.text
    finally:
        seed.db.office_members.update_one({"office_id": cont["oid"], "user_id": cont["uid"]}, {"$set": {"role": "proprietario"}})


# ---- Créditos extras ligados ao pacote (in-process, sem chamada externa)
@pytest.fixture(scope="module")
def srv():
    import server
    loop = asyncio.new_event_loop()
    yield server, loop
    loop.close()


def _prep(oid, notas=38, pacote=0):
    mes = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m")
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "plano": "ilim_contador"}}, upsert=True)
    seed.db.franquia_mes.delete_many({"office_id": oid})
    seed.db.franquia_mes.insert_one({"office_id": oid, "mes": mes, "notas": notas, "excedente_autorizado": {"notas": True}})
    seed.db.credit_grants.delete_many({"office_id": oid})
    if pacote:
        seed.db.credit_grants.insert_one({"grant_id": f"gr_TEST_{uuid.uuid4().hex[:8]}", "office_id": oid, "tipo": "pacote", "prioridade": 2, "quantidade": pacote, "concedido": pacote,
                                          "ativo": True, "expira_em": dt.datetime.utcnow() + dt.timedelta(days=365), "at": dt.datetime.utcnow()})
    return mes


def test_fiscal_sem_pacote_402_fiscal03(cont, srv):
    server, loop = srv
    _prep(cont["oid"], pacote=0)
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:
        loop.run_until_complete(server._fiscal_conferir({"office_id": cont["oid"]}, "emissao-nfse"))
    assert e.value.status_code == 402 and e.value.detail["codigo"] == "FISCAL-03"


def test_fiscal_pacote_vencido_402(cont, srv):
    server, loop = srv
    _prep(cont["oid"], pacote=0)
    seed.db.credit_grants.insert_one({"grant_id": f"gr_TEST_{uuid.uuid4().hex[:8]}", "office_id": cont["oid"], "tipo": "pacote", "prioridade": 2, "quantidade": 3, "ativo": True,
                                      "expira_em": dt.datetime.utcnow() - dt.timedelta(days=1), "at": dt.datetime.utcnow()})
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:
        loop.run_until_complete(server._fiscal_conferir({"office_id": cont["oid"]}, "emissao-nfse"))
    assert e.value.detail["codigo"] == "FISCAL-03"


def test_fiscal_com_pacote_passa_e_resumo(cont, srv):
    server, loop = srv
    _prep(cont["oid"], pacote=2)
    loop.run_until_complete(server._fiscal_conferir({"office_id": cont["oid"]}, "emissao-nfse"))  # não levanta
    r = requests.get(f"{API}/office/fiscal", headers=cont["h"])
    assert r.status_code == 200, r.text
    assert r.json()["pacote"] == 2 and r.json()["itens"]["notas"]["franquia"] == 38


def test_franquia_uso_debita_pacote_sem_excedente(cont, srv):
    server, loop = srv
    mes = _prep(cont["oid"], pacote=2)
    out = loop.run_until_complete(server._franquia_uso({"office_id": cont["oid"]}, "notas"))
    assert out["notas"] == 39 and out["excedente"] == 0
    g = seed.db.credit_grants.find_one({"office_id": cont["oid"], "tipo": "pacote"})
    assert g["quantidade"] == 1
    u = seed.db.credit_usos_extra.find_one({"office_id": cont["oid"]})
    assert u and u["grant_id"] == g["grant_id"] and u["motivo"].startswith("notas:")
    assert seed.db.invoice_lines.count_documents({"office_id": cont["oid"], "tipo": "excedente"}) == 0
    assert seed.db.franquia_mes.find_one({"office_id": cont["oid"], "mes": mes})["notas"] == 39


def test_franquia_uso_dentro_nao_debita(cont, srv):
    server, loop = srv
    _prep(cont["oid"], notas=10, pacote=2)
    seed.db.credit_usos_extra.delete_many({"office_id": cont["oid"]})
    loop.run_until_complete(server._franquia_uso({"office_id": cont["oid"]}, "notas"))
    assert seed.db.credit_grants.find_one({"office_id": cont["oid"], "tipo": "pacote"})["quantidade"] == 2
    assert seed.db.credit_usos_extra.count_documents({"office_id": cont["oid"]}) == 0


def test_pacote_comprado_vence_em_12_meses(cont, srv):
    """Pedido pago simulado: conceder pelo fluxo de pedido pago (cobranca) grava expira_em = paid_at + 365 dias."""
    server, loop = srv
    import cobranca
    oid = cont["oid"]
    order_id = f"TEST_ord_{uuid.uuid4().hex[:8]}"
    paid = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    seed.db.billing_orders.insert_one({"order_id": order_id, "office_id": oid, "status": "aguardando_pagamento",
                                       "itens": [{"tipo": "pacote", "codigo": "pacote_50", "descricao": "TEST_ pacote", "valor": 199.0, "creditos": 50, "bonus": 0}]})
    try:
        loop.run_until_complete(cobranca.pagar_pedido(server.db, order_id))
        g = seed.db.credit_grants.find_one({"office_id": oid, "origem": f"{order_id}:0"})
        assert g and g["tipo"] == "pacote" and g["quantidade"] == 50
        assert g["expira_em"] is not None
        assert abs((g["expira_em"] - g["paid_at"]) - dt.timedelta(days=365)) < dt.timedelta(seconds=2), (g["expira_em"], g["paid_at"])
    finally:
        seed.db.billing_orders.delete_many({"order_id": order_id})
        seed.db.invoice_lines.delete_many({"ref": order_id})
