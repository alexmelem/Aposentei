"""Iter283: NFS-e (ACBr, SEM chamada real: chamar é monkeypatched), Gestão (financeiro/notas recebidas/estoque/impostos), CRM empresa e CRM pela IA."""
import asyncio
import datetime as dt
import sys
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
import os  # noqa: E402

API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

COLS = ("gestao_lanc", "gestao_notas_rec", "gestao_estoque", "gestao_mov", "office_clients", "nfse_pacote", "nfse_log", "nfse_emitentes", "nfse_notas",
        "office_obrigacoes", "office_crm_contatos", "office_crm_tarefas")
CNPJ_OK = "11222333000181"
HOJE = dt.date.today()
NOTA = {"cnpj": CNPJ_OK, "tomador_doc": "52998224725", "tomador_nome": "TEST_ Ana", "valor": 100, "descricao": "Servico teste", "codigo_servico": "010101"}
EMIT = {"cnpj": CNPJ_OK, "nome_razao_social": "TEST_ X", "email": "a@b.com", "logradouro": "Rua A", "numero": "1", "bairro": "Centro",
        "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"}


def _office(kind):
    uid, tok = seed.criar_usuario(f"TEST_ Iter283 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter283 {kind}", "kind": kind}, headers=h)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    return {"uid": uid, "h": h, "oid": oid}


@pytest.fixture(scope="module")
def offs():
    o = {k: _office(k) for k in ("empresa", "contabil", "escritorio")}
    yield o
    for x in o.values():
        for c in COLS:
            seed.db[c].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])


@pytest.fixture(scope="module")
def loop():
    lp = asyncio.new_event_loop()
    yield lp
    lp.close()


@pytest.fixture(scope="module")
def srv():
    import server
    return server


def _ctx(o, isento=False):
    off = seed.db.offices.find_one({"office_id": o["oid"]}, {"_id": 0})
    return {"office_id": o["oid"], "office": off, "role": "proprietario", "user_id": o["uid"], "isento": isento}


def _det(r):
    d = r.json().get("detail")
    return d.get("codigo") if isinstance(d, dict) else d


# ---- NFS-e: validações sem ACBr
def test_nfse_estado_perfis(offs):
    for k in ("empresa", "contabil"):
        r = requests.get(f"{API}/office/nfse/estado", headers=offs[k]["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["usos_por_credito"] == 20 and j["perfil"] == k and isinstance(j["producao"], bool) and j["emitentes"] == []
    r = requests.get(f"{API}/office/nfse/estado", headers=offs["escritorio"]["h"])
    assert r.status_code == 403 and _det(r) == "NF-00"


def test_nfse_cnpj_invalido_e_sem_emitente(offs):
    r = requests.post(f"{API}/office/nfse/emitentes", json={**EMIT, "cnpj": "11222333000100"}, headers=offs["empresa"]["h"])
    assert r.status_code == 422 and _det(r) == "NF-04", r.text
    r = requests.post(f"{API}/office/nfse/notas", json=NOTA, headers=offs["empresa"]["h"])
    assert r.status_code == 404 and _det(r) == "NF-06", r.text


def test_nfse_sem_certificado_e_previa(offs):
    o = offs["empresa"]
    seed.db.nfse_emitentes.insert_one({"office_id": o["oid"], "cnpj": CNPJ_OK, "removido_em": None, "emit_id": "em_test283", "certificado_ok": False,
                                       "config_ok": False, "proximo_numero": 1, "regime": "simples", "codigo_municipio": "3550308", "uf": "SP", "nome": "TEST_ X"})
    r = requests.post(f"{API}/office/nfse/notas", json=NOTA, headers=o["h"])
    assert r.status_code == 409 and _det(r) == "NF-07", r.text
    seed.db.nfse_emitentes.update_one({"office_id": o["oid"], "cnpj": CNPJ_OK}, {"$set": {"certificado_ok": True}})
    saldo0 = requests.get(f"{API}/office/nfse/estado", headers=o["h"]).json()["saldo"]
    r = requests.post(f"{API}/office/nfse/notas", json={**NOTA, "tomador_doc": "52998224700", "aliquota": 1.5}, headers=o["h"])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["previa"] is True
    txt = " ".join(a["texto"] for a in j["avisos"])
    assert "dígito inválido" in txt and "2% a 5%" in txt, j["avisos"]
    assert requests.get(f"{API}/office/nfse/estado", headers=o["h"]).json()["saldo"] == saldo0
    assert seed.db.nfse_notas.count_documents({"office_id": o["oid"]}) == 0


# ---- NFS-e: cobrança por uso (_nf_uso) com chamar monkeypatched
def test_nf_uso_sem_saldo_402(offs, srv, loop, monkeypatch):
    o = offs["contabil"]
    calls = []

    async def fake(*a, **k):
        calls.append(a)
        return {}
    monkeypatch.setattr(srv._nf, "chamar", fake)
    if loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"] >= 1:
        pytest.skip("office de teste nasceu com crédito")
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv._nf_uso(_ctx(o), "GET", "/x", motivo="t"))
    assert e.value.status_code == 402 and e.value.detail["codigo"] == "PL-01" and calls == []


@pytest.mark.skip(reason="modelo antigo (pacote de usos/créditos): substituído pela franquia e excedente da especificação v1.0")
def test_nf_uso_pacote_20_e_erros(offs, srv, loop, monkeypatch):
    o = offs["contabil"]
    loop.run_until_complete(srv._cob.conceder(srv.db, o["oid"], "pacote", 1, 0, f"teste-iter283-{uuid.uuid4().hex[:6]}"))
    s0 = loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"]

    async def ok(*a, **k):
        return {"ok": 1}
    monkeypatch.setattr(srv._nf, "chamar", ok)
    loop.run_until_complete(srv._nf_uso(_ctx(o), "GET", "/x", motivo="t"))
    assert seed.db.franquia_mes.find_one({"office_id": o["oid"]})["notas"] >= 1  # v1.0: a nota conta na franquia do plano
    seed.db.subscriptions.delete_one({"office_id": o["oid"], "plano": "ilim_empresa"})
    assert loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"] == s0 - 1
    loop.run_until_complete(srv._nf_uso(_ctx(o), "GET", "/x", motivo="t"))
    assert seed.db.nfse_pacote.find_one({"office_id": o["oid"]})["pendentes"] == 18
    assert loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"] == s0 - 1
    for st, code, cod in ((400, 422, "NF-02"), (500, 502, "NF-02"), (403, 502, "NF-12")):
        async def err(*a, _st=st, **k):
            raise srv._nf.AcbrErro(_st, ["campo X inválido"])
        monkeypatch.setattr(srv._nf, "chamar", err)
        with pytest.raises(srv.HTTPException) as e:
            loop.run_until_complete(srv._nf_uso(_ctx(o), "GET", "/x", motivo="t"))
        assert e.value.status_code == code and e.value.detail["codigo"] == cod and ("campo X" in e.value.detail["texto"] or cod == "NF-12")
    import httpx

    async def timeout(*a, **k):
        raise httpx.ConnectTimeout("t")
    monkeypatch.setattr(srv._nf, "chamar", timeout)
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv._nf_uso(_ctx(o), "GET", "/x", motivo="t"))
    assert e.value.status_code == 502 and e.value.detail["codigo"] == "NF-03"
    assert seed.db.nfse_pacote.find_one({"office_id": o["oid"]})["pendentes"] == 18  # erro não gasta


def test_nf_emitir_confirmado_cria_receber(offs, srv, loop, monkeypatch):
    o = offs["empresa"]
    seed.db.subscriptions.update_one({"office_id": o["oid"]}, {"$set": {"ilimitado": True, "status": "ativa", "plano": "ilim_empresa", "user_id": o["uid"]}}, upsert=True)  # franquia v1.0
    seen = {}

    async def fake(metodo, caminho, json=None, bruto=False):
        seen.update(m=metodo, c=caminho, j=json)
        return {"id": "lote1", "documentos": [{"id": "acbr1", "status": "processando"}]}
    monkeypatch.setattr(srv._nf, "chamar", fake)
    monkeypatch.setattr(srv._nf, "ativo", lambda: True)
    out = loop.run_until_complete(srv.nf_emitir(srv.NfNotaIn(**NOTA, confirmar=True, referencia=f"t283-{uuid.uuid4().hex[:6]}"), _ctx(o)))
    assert out["status"] == "processando" and seen["c"] == "/nfse/dps/lotes"
    assert seen["j"]["documentos"][0]["infDPS"]["prest"]["CNPJ"] == CNPJ_OK
    n = seed.db.nfse_notas.find_one({"nf_id": out["nf_id"]})
    assert n["acbr_id"] == "acbr1" and n["numero_dps"] == 1
    lc = seed.db.gestao_lanc.find_one({"office_id": o["oid"], "origem": "nfse", "nf_id": out["nf_id"]})
    assert lc and lc["tipo"] == "receber" and lc["valor"] == 100
    assert seed.db.franquia_mes.find_one({"office_id": o["oid"]})["notas"] >= 1  # v1.0: a nota conta na franquia do plano
    seed.db.subscriptions.delete_one({"office_id": o["oid"], "plano": "ilim_empresa"})
    r = requests.get(f"{API}/office/nfse/notas", headers=o["h"])
    assert r.status_code == 200 and r.json()["notas"][0]["nf_id"] == out["nf_id"]


# ---- Gestão: financeiro (todos os perfis)
def test_gestao_financeiro_fluxo(offs):
    for k in ("escritorio", "contabil", "empresa"):
        h = offs[k]["h"]
        a = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_ Venda", "valor": 1000, "vencimento": HOJE.isoformat()}, headers=h)
        b = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": "pagar", "descricao": "TEST_ Aluguel", "valor": 400,
                                                                    "vencimento": (HOJE - dt.timedelta(days=40)).isoformat()}, headers=h)
        assert a.status_code == 200 and b.status_code == 200, (k, a.text, b.text)
        j = requests.get(f"{API}/office/gestao/financeiro", headers=h).json()
        f = j["fluxo"]
        assert f["a_pagar"] >= 400 and f["atrasado_pagar"] >= 400 and f["a_receber"] >= 1000, (k, f)
        lid = a.json()["lanc_id"]
        assert requests.patch(f"{API}/office/gestao/lancamentos/{lid}", json={"pago": True}, headers=h).status_code == 200
        f2 = requests.get(f"{API}/office/gestao/financeiro", headers=h).json()["fluxo"]
        assert f2["entradas"] == f["entradas"] + 1000 and f2["a_receber"] == f["a_receber"] - 1000
        assert f2["saldo_mes"] == round(f2["entradas"] - f2["saidas"], 2) and f2["previsto"] == round(f2["saldo_mes"] + f2["a_receber"] - f2["a_pagar"], 2)
        rem = requests.patch(f"{API}/office/gestao/lancamentos/{b.json()['lanc_id']}", json={"remover": True}, headers=h)
        assert rem.status_code == 200
        assert b.json()["lanc_id"] not in [x["lanc_id"] for x in requests.get(f"{API}/office/gestao/financeiro", headers=h).json()["lancamentos"]]
        assert requests.patch(f"{API}/office/gestao/lancamentos/lc_nao", json={"pago": True}, headers=h).status_code == 404


def test_gestao_cliente_de_outro_escritorio_404(offs):
    r = requests.post(f"{API}/office/crm/clientes", json={"name": "TEST_ Cli283"}, headers=offs["contabil"]["h"])
    assert r.status_code in (200, 201), r.text
    cid = r.json()["client_id"]
    r = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_ X", "valor": 1, "vencimento": HOJE.isoformat(), "client_id": cid},
                      headers=offs["empresa"]["h"])
    assert r.status_code == 404, r.text
    r = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_ Hon", "valor": 50, "vencimento": HOJE.isoformat(), "client_id": cid},
                      headers=offs["contabil"]["h"])
    assert r.status_code == 200
    j = requests.get(f"{API}/office/gestao/financeiro?client_id={cid}", headers=offs["contabil"]["h"]).json()
    assert [x["cliente_nome"] for x in j["lancamentos"]] == ["TEST_ Cli283"]


def test_gestao_empresa_only_403(offs):
    for k in ("escritorio", "contabil"):
        for path in ("notas-recebidas", "estoque", "impostos"):
            r = requests.get(f"{API}/office/gestao/{path}", headers=offs[k]["h"])
            assert r.status_code == 403 and _det(r) == "GE-01", (k, path, r.text)


def test_gestao_notas_recebidas(offs):
    h = offs["empresa"]["h"]
    nr = {"fornecedor": "TEST_ Forn", "numero": "12", "valor": 250, "emissao": HOJE.isoformat(), "vencimento": HOJE.isoformat()}
    r = requests.post(f"{API}/office/gestao/notas-recebidas", json=nr, headers=h)
    assert r.status_code == 200, r.text
    lid = r.json()["lanc_id"]
    assert requests.post(f"{API}/office/gestao/notas-recebidas", json=nr, headers=h).status_code == 409
    lc = [x for x in requests.get(f"{API}/office/gestao/financeiro", headers=h).json()["lancamentos"] if x["lanc_id"] == lid]
    assert lc and lc[0]["tipo"] == "pagar" and lc[0]["origem"] == "nota_recebida"
    assert any(n["numero"] == "12" for n in requests.get(f"{API}/office/gestao/notas-recebidas", headers=h).json()["notas"])


def test_gestao_estoque(offs):
    h = offs["empresa"]["h"]
    iid = requests.post(f"{API}/office/gestao/estoque", json={"nome": "TEST_ Caneta", "minimo": 5}, headers=h).json()["item_id"]
    r = requests.post(f"{API}/office/gestao/estoque/{iid}/mov", json={"tipo": "entrada", "qtd": 6}, headers=h).json()
    assert r == {"saldo": 6, "baixo": False, "lanc_id": None}
    r = requests.post(f"{API}/office/gestao/estoque/{iid}/mov", json={"tipo": "saida", "qtd": 10}, headers=h)
    assert r.status_code == 409 and _det(r) == "GE-03"
    assert requests.post(f"{API}/office/gestao/estoque/{iid}/mov", json={"tipo": "saida", "qtd": 1}, headers=h).json() == {"saldo": 5, "baixo": True, "lanc_id": None}
    it = next(i for i in requests.get(f"{API}/office/gestao/estoque", headers=h).json()["itens"] if i["item_id"] == iid)
    assert it["saldo"] == 5 and it["baixo"] is True
    assert requests.post(f"{API}/office/gestao/estoque/it_nao/mov", json={"tipo": "entrada", "qtd": 1}, headers=h).status_code == 404


def test_gestao_impostos(offs):
    h = offs["empresa"]["h"]
    assert requests.get(f"{API}/office/gestao/impostos", headers=h).json()["itens"] == []
    assert requests.put(f"{API}/office/gestao/impostos", json={"regime": "Regime X"}, headers=h).status_code == 422
    assert requests.put(f"{API}/office/gestao/impostos", json={"regime": "Lucro Presumido", "tem_funcionarios": True}, headers=h).status_code == 200
    j = requests.get(f"{API}/office/gestao/impostos", headers=h).json()
    assert j["cfg"]["regime"] == "Lucro Presumido" and j["itens"]
    assert all(i["vencimento"] >= HOJE.isoformat() for i in j["itens"]) and any(i["dica"] for i in j["itens"])


def test_gestao_lembrar_uma_vez(offs, srv, loop, monkeypatch):
    o = offs["empresa"]
    lid = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": "pagar", "descricao": "TEST_ Lembrar", "valor": 9,
                                                                   "vencimento": (HOJE + dt.timedelta(days=1)).isoformat()}, headers=o["h"]).json()["lanc_id"]
    sent = []

    async def fake_notify(uid, titulo, texto, *a, **k):
        if "TEST_ Lembrar" in texto:
            sent.append(uid)
    monkeypatch.setattr(srv, "_notify", fake_notify)
    loop.run_until_complete(srv._gestao_lembrar())
    loop.run_until_complete(srv._gestao_lembrar())
    assert sent == [o["uid"]], sent
    assert seed.db.gestao_lanc.find_one({"lanc_id": lid})["avisos"] == ["vence"]


# ---- CRM empresa e CRM pela IA
def test_crm_funil_empresa(offs):
    r = requests.get(f"{API}/office/crm/funil", headers=offs["empresa"]["h"])
    assert r.status_code == 200, r.text
    assert "venda" in str(r.json()).lower() or "cliente" in str(r.json()).lower()


def test_crm_personalizar_gates(offs, srv, loop):
    h = offs["empresa"]["h"]
    assert requests.post(f"{API}/office/crm/personalizar", json={"descricao": "curto"}, headers=h).status_code == 422
    s = loop.run_until_complete(srv._cob.saldo(srv.db, offs["empresa"]["oid"]))["total"]
    if s < 2:
        r = requests.post(f"{API}/office/crm/personalizar", json={"descricao": "Loja de roupas com venda no balcao e pelo Instagram"}, headers=h)
        assert r.status_code == 402 and _det(r) == "CR-01", r.text


def test_crm_personalizar_ia_real(offs, srv, loop):
    o = offs["empresa"]
    h = o["h"]
    loop.run_until_complete(srv._cob.conceder(srv.db, o["oid"], "pacote", 3, 0, f"teste-iter283-{uuid.uuid4().hex[:6]}"))
    assert requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h).status_code == 200
    antes = requests.get(f"{API}/office/crm/funil", headers=h).json()
    s0 = loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"]
    r = requests.post(f"{API}/office/crm/personalizar", json={"descricao": "Pet shop com banho e tosa: cliente agenda, traz o pet, paga e volta todo mes."}, headers=h, timeout=150)
    assert r.status_code == 200, r.text
    assert loop.run_until_complete(srv._cob.saldo(srv.db, o["oid"]))["total"] == s0 - 2
    cu = seed.db.offices.find_one({"office_id": o["oid"]})["crm_custom"]
    depois = requests.get(f"{API}/office/crm/funil", headers=h).json()
    assert cu and set(cu["funis"]) and str(depois) != str(antes)
    assert requests.delete(f"{API}/office/crm/personalizar", headers=h).status_code == 200
    assert "crm_custom" not in seed.db.offices.find_one({"office_id": o["oid"]})
    assert str(requests.get(f"{API}/office/crm/funil", headers=h).json()) == str(antes)


# ---- Regressão: prazos do cliente (ICMS/ISS) e PATCH obrigação com fixar
def test_regressao_prazos_e_fixar(offs):
    h = offs["contabil"]["h"]
    cid = requests.post(f"{API}/office/crm/clientes", json={"name": "TEST_ Presumido283", "etapa": "analise", "area": "Lucro Presumido"}, headers=h).json()["client_id"]
    obs = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-12&client_id={cid}", headers=h).json()["obrigacoes"]
    ch = {o["chave"]: o for o in obs}
    assert {"cbs_ibs_teste", "icms", "iss"} <= set(ch), list(ch)
    r = requests.patch(f"{API}/office/crm/clientes/{cid}", json={"prazos": {"icms": 9}}, headers=h)
    assert r.status_code == 200, r.text
    ob = {o["chave"]: o for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-12&client_id={cid}", headers=h).json()["obrigacoes"]}
    assert ob["icms"]["vencimento"][8:] in ("08", "09"), ob["icms"]["vencimento"]  # dia 9 (antecipa se não útil)
    r = requests.patch(f"{API}/office/crm/clientes/{cid}", json={"prazos": {"irpj": 9}}, headers=h)
    assert r.status_code == 422 and _det(r) == "CC-09", r.text
    r = requests.patch(f"{API}/office/crm/obrigacoes/{ob['iss']['ob_id']}", json={"vencimento": "2027-01-14", "fixar": True}, headers=h)
    assert r.status_code == 200, r.text
    ob = {o["chave"]: o for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-12&client_id={cid}", headers=h).json()["obrigacoes"]}
    assert ob["iss"]["vencimento"] == "2027-01-14"
    cli = requests.get(f"{API}/office/crm/clientes/{cid}", headers=h).json()["cliente"]
    assert (cli.get("prazos") or {}).get("iss") == 14 and (cli.get("prazos") or {}).get("icms") == 9, cli.get("prazos")
