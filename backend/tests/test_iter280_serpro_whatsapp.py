"""Iter280: conferência no Serpro (DAS/PGDAS-D/DCTFWeb), envio do relatório pelo WhatsApp e trilha do Integra Contador por cliente."""
import asyncio
import datetime as dt
import os
import sys
import uuid
from datetime import date
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402
import rotina_contabil as rot  # noqa: E402

COLS = ("office_obrigacoes", "office_crm_rotinas", "office_crm_tarefas", "office_crm_contatos", "office_clients", "office_crm_fechamentos",
        "integra_vinculados", "integra_contador_log", "office_wa_msgs", "office_wa_conversas", "integra_contador")
DOC_A, DOC_B = "11222333000181", "99888777000181"  # mesmo final 0181


def _office(kind, crm=True):
    uid, tok = seed.criar_usuario(f"TEST_ Iter280 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter280 {kind}", "kind": kind}, headers=h)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    if crm:
        seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    return uid, h, oid


def _cleanup(uid, oid):
    for c in COLS:
        seed.db[c].delete_many({"office_id": oid})
    seed.apagar(uid, [oid])


@pytest.fixture(scope="module")
def loop():
    lp = asyncio.new_event_loop()
    yield lp
    lp.close()


@pytest.fixture(scope="module")
def srv():
    import server
    return server


@pytest.fixture(scope="module")
def cont():
    uid, h, oid = _office("contabil")
    cids = {}
    for nome, func in (("TEST_ Alfa Ltda", True), ("TEST_ Beta Ltda", True), ("TEST_ Gama SemVinc", False)):
        r = requests.post(f"{API}/office/crm/clientes", json={"name": nome, "etapa": "analise", "area": "Simples Nacional"}, headers=h)
        assert r.status_code in (200, 201), r.text
        cids[nome] = r.json()["client_id"]
        requests.patch(f"{API}/office/crm/clientes/{cids[nome]}", json={"porte": "ME", "tem_funcionarios": func}, headers=h)
    for nome, doc in (("TEST_ Alfa Ltda", DOC_A), ("TEST_ Beta Ltda", DOC_B)):
        seed.db.integra_vinculados.insert_one({"office_id": oid, "vinc_id": f"icv_{uuid.uuid4().hex[:12]}", "nome": nome, "documento": doc, "client_id": cids[nome],
                                               "procuracao": {"status": "ativa", "ate": "2027-12-31"}, "criado_em": dt.datetime.now(dt.timezone.utc), "removido_em": None})
    # gera as obrigações de 11/2026
    r = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11", headers=h)
    assert r.status_code == 200, r.text
    off = seed.db.offices.find_one({"office_id": oid}, {"_id": 0})
    ctx = {"office_id": oid, "office": off, "role": "proprietario", "user_id": uid, "isento": True}
    yield {"h": h, "oid": oid, "uid": uid, "cids": cids, "ctx": ctx}
    _cleanup(uid, oid)


# ---- rotina_contabil: pedido e prova (conservador)
def test_pedido_serpro():
    assert rot.pedido_serpro("pgdasd", 2026, 11, date(2026, 12, 20)) == {"periodoApuracao": "202611"}
    assert rot.pedido_serpro("dctfweb", 2026, 11, date(2026, 12, 20)) == {"categoria": "GERAL_MENSAL", "anoPA": "2026", "mesPA": "11"}
    assert rot.pedido_serpro("das", 2026, 12, date(2027, 1, 25)) == {"dataInicial": "2027-01-01", "dataFinal": "2027-01-25"}


def test_confirmado_serpro_casos():
    assert rot.confirmado_serpro("pgdasd", {"dados": '{"numeroDeclaracao":"1","periodoApuracao":202611}'}, 2026, 11).startswith("declaração PGDAS-D")
    assert rot.confirmado_serpro("pgdasd", {"dados": '{"numeroDeclaracao":"1","periodoApuracao":202610}'}, 2026, 11) == ""
    assert rot.confirmado_serpro("das", {"dados": [{"tipoDocumento": "DARF", "periodoApuracao": "2026-10"}]}, 2026, 10) == ""
    assert rot.confirmado_serpro("das", {"dados": [{"tipoDocumento": "DAS", "periodoApuracao": "2026-10"}]}, 2026, 10) != ""
    assert rot.confirmado_serpro("dctfweb", {"dados": {"numeroRecibo": "123", "anoPA": "2026", "mesPA": "11"}}, 2026, 11) != ""
    assert rot.confirmado_serpro("dctfweb", {"dados": {"numeroRecibo": "123", "mesPA": "11"}}, 2026, 11) == ""  # sem o ano não confirma
    assert rot.confirmado_serpro("dctfweb", {"dados": None}, 2026, 11) == ""
    assert rot.confirmado_serpro("das", {"dados": "não é json"}, 2026, 11) == ""
    assert rot.confirmado_serpro("das", "x", 2026, 11) == ""


def test_confirmado_serpro_das_falso_positivo_vencimento():
    """DAS da competência 10 pago com atraso traz dataVencimento 2026-11-20: não deve confirmar a competência 11."""
    resp = {"dados": [{"tipoDocumento": "DAS", "periodoApuracao": "2026-10", "dataVencimento": "2026-11-20", "dataArrecadacao": "2026-12-05"}]}
    assert rot.confirmado_serpro("das", resp, 2026, 11) == "", "falso positivo: período casou com a data de vencimento"


# ---- HTTP: gates e campos novos
def test_obrigacoes_campos_serpro(cont):
    j = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11", headers=cont["h"]).json()
    obs = j["obrigacoes"]
    assert obs and all("confirmado_serpro" in o and "confere_serpro" in o for o in obs)
    m = {o["chave"]: o["confere_serpro"] for o in obs}
    assert m.get("das") is True and m.get("pgdasd") is True and m.get("dctfweb") is True and m.get("esocial") is False


def test_conferir_serpro_sem_integra(cont):
    r = requests.post(f"{API}/office/crm/obrigacoes/conferir-serpro", json={"mes": "2026-11"}, headers=cont["h"])
    assert r.status_code in (409, 503), r.text
    assert r.json()["detail"]["codigo"] in ("IC-03", "IC-00")


def test_conferir_serpro_gates():
    uid, h, oid = _office("escritorio")
    try:
        r = requests.post(f"{API}/office/crm/obrigacoes/conferir-serpro", json={}, headers=h)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "CC-01", r.text
        r = requests.post(f"{API}/office/crm/relatorio/whatsapp", json={"client_id": "x"}, headers=h)
        assert r.status_code == 403, r.text
    finally:
        _cleanup(uid, oid)
    uid, h, oid = _office("contabil", crm=False)
    try:
        assert requests.post(f"{API}/office/crm/obrigacoes/conferir-serpro", json={}, headers=h).status_code == 402
        assert requests.post(f"{API}/office/crm/relatorio/whatsapp", json={"client_id": "x"}, headers=h).status_code == 402
    finally:
        _cleanup(uid, oid)


def test_whatsapp_cc04_cc05_e_tem_whatsapp(cont):
    h, cid = cont["h"], cont["cids"]["TEST_ Gama SemVinc"]
    assert requests.get(f"{API}/office/crm/relatorio?client_id={cid}", headers=h).json()["cliente"]["tem_whatsapp"] is False
    r = requests.post(f"{API}/office/crm/relatorio/whatsapp", json={"client_id": cid}, headers=h)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CC-04", r.text
    assert requests.patch(f"{API}/office/crm/clientes/{cid}", json={"whatsapp": "(11) 98765-4321"}, headers=h).status_code == 200
    assert requests.get(f"{API}/office/crm/relatorio?client_id={cid}", headers=h).json()["cliente"]["tem_whatsapp"] is True
    r = requests.post(f"{API}/office/crm/relatorio/whatsapp", json={"client_id": cid}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CC-05", r.text
    assert requests.post(f"{API}/office/crm/relatorio/whatsapp", json={"client_id": "cli_naoexiste"}, headers=h).status_code == 404


# ---- _obrig_serpro com Serpro falso
def _fake_exec(calls, respostas):
    async def fake(ctx, est, servico, contribuinte, dados, vinc=None):
        calls.append((servico, contribuinte, dados, (vinc or {}).get("vinc_id")))
        r = respostas.get(servico)
        if isinstance(r, Exception):
            raise r
        return {"status_http": 200, "resposta": r or {}}
    return fake


def test_obrig_serpro_confirma_e_nao_confirma(cont, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {
        "pgdasd_ultima": {"dados": '{"numeroDeclaracao":"1","periodoApuracao":202611}'},
        "pagamentos": {"dados": [{"tipoDocumento": "DARF", "periodoApuracao": "2026-10"}]},
        "dctfweb_recibo": {"dados": None}}))
    alfa, gama = cont["cids"]["TEST_ Alfa Ltda"], cont["cids"]["TEST_ Gama SemVinc"]
    out = loop.run_until_complete(srv._obrig_serpro(cont["ctx"], {}, {"competencia": "11/2026", "client_id": {"$in": [alfa, gama]}}))
    assert {c[0] for c in calls} == {"pgdasd_ultima", "pagamentos", "dctfweb_recibo"}, calls
    assert all(c[1] == DOC_A for c in calls)
    assert ("pgdasd_ultima", DOC_A, {"periodoApuracao": "202611"}) == calls[[c[0] for c in calls].index("pgdasd_ultima")][:3]
    assert out["confirmadas"] == 1 and out["conferidas"] == 3, out
    assert out["sem_procuracao"] == 2, out  # Gama sem vinculado: DAS + PGDAS-D (sem funcionários)
    db = seed.db
    pg = db.office_obrigacoes.find_one({"office_id": cont["oid"], "client_id": alfa, "competencia": "11/2026", "chave": "pgdasd"})
    das = db.office_obrigacoes.find_one({"office_id": cont["oid"], "client_id": alfa, "competencia": "11/2026", "chave": "das"})
    assert pg["status"] == "feito" and pg["confirmado_serpro"] is True and pg["nota"].startswith("Confirmado no Serpro") and pg.get("serpro_conferido_em")
    assert das["status"] == "pendente" and not das.get("confirmado_serpro") and das.get("serpro_conferido_em")
    assert db.office_crm_contatos.count_documents({"office_id": cont["oid"], "client_id": alfa, "tipo": "sistema", "texto": {"$regex": "confirmado no Serpro"}}) == 1
    # API mostra o selo e o relatório traz o ato
    j = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={alfa}", headers=cont["h"]).json()
    o = next(x for x in j["obrigacoes"] if x["chave"] == "pgdasd")
    assert o["confirmado_serpro"] is True and o["status"] == "feito"
    hoje = dt.date.today().isoformat()
    rel = requests.get(f"{API}/office/crm/relatorio?client_id={alfa}&de={hoje}&ate={hoje}", headers=cont["h"]).json()
    assert any(a["tipo"] == "Confirmado no Serpro" for a in rel["atos"]), rel["atos"]
    # 2ª rodada: o que já está feito não é consultado de novo
    calls.clear()
    loop.run_until_complete(srv._obrig_serpro(cont["ctx"], {}, {"competencia": "11/2026", "client_id": {"$in": [alfa]}}))
    assert "pgdasd_ultima" not in {c[0] for c in calls}


def test_obrig_serpro_sem_creditos_para(cont, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {k: srv.HTTPException(status_code=402, detail="x") for k in ("pgdasd_ultima", "pagamentos", "dctfweb_recibo")}))
    beta = cont["cids"]["TEST_ Beta Ltda"]
    out = loop.run_until_complete(srv._obrig_serpro(cont["ctx"], {}, {"competencia": "11/2026", "client_id": {"$in": [beta]}}))
    assert out.get("sem_creditos") is True and len(calls) == 1 and out["conferidas"] == 0, out


def test_obrig_serpro_erro_conta_erros(cont, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {k: srv.HTTPException(status_code=502, detail="x") for k in ("pgdasd_ultima", "pagamentos", "dctfweb_recibo")}))
    beta = cont["cids"]["TEST_ Beta Ltda"]
    out = loop.run_until_complete(srv._obrig_serpro(cont["ctx"], {}, {"competencia": "11/2026", "client_id": {"$in": [beta]}}))
    assert out["erros"] == 3 and out["confirmadas"] == 0 and not out.get("sem_creditos"), out


def test_obrig_serpro_contador_mudou_no_meio(cont, srv, loop, monkeypatch):
    """Se o contador muda a obrigação durante a consulta, vale o dele (e não deveria contar como confirmada)."""
    beta = cont["cids"]["TEST_ Beta Ltda"]
    oid = cont["oid"]

    async def fake(ctx, est, servico, contribuinte, dados, vinc=None):
        if servico == "pgdasd_ultima":
            await srv.db.office_obrigacoes.update_one({"office_id": oid, "client_id": beta, "competencia": "11/2026", "chave": "pgdasd"},
                                                      {"$set": {"status": "dispensado", "nota": "TEST_ contador"}})
            return {"status_http": 200, "resposta": {"dados": '{"numeroDeclaracao":"9","periodoApuracao":202611}'}}
        return {"status_http": 200, "resposta": {}}
    monkeypatch.setattr(srv, "_ic_executar", fake)
    out = loop.run_until_complete(srv._obrig_serpro(cont["ctx"], {}, {"competencia": "11/2026", "client_id": {"$in": [beta]}, "chave": "pgdasd"}))
    pg = seed.db.office_obrigacoes.find_one({"office_id": oid, "client_id": beta, "competencia": "11/2026", "chave": "pgdasd"})
    assert pg["status"] == "dispensado" and pg["nota"] == "TEST_ contador" and not pg.get("confirmado_serpro")
    item = next(i for i in out["itens"] if i["ob_id"] == pg["ob_id"])
    assert item["confirmada"] is False
    assert out["confirmadas"] == 0, f"contador de confirmadas inclui obrigação não alterada: {out}"


def test_endpoint_conferir_com_ic_pronto_falso(cont, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {}))

    async def pronto(ctx):
        return {"pronto": True, "cnpj_autor": "11444777000161"}
    monkeypatch.setattr(srv, "_ic_pronto", pronto)
    out = loop.run_until_complete(srv.crm_obrig_conferir(srv.ConfSerproIn(mes="2026-11"), ctx=cont["ctx"]))
    assert {"conferidas", "confirmadas", "sem_procuracao", "erros", "itens"} <= set(out) and out["confirmadas"] == 0


# ---- trilha do Integra Contador por cliente (doc_hash/vinc_id/client_id)
def test_trilha_por_cliente_mesmo_final(cont, srv, loop, monkeypatch):
    async def tok(*a, **k):
        return ""
    monkeypatch.setattr(srv, "_ic_token_procurador", tok)
    monkeypatch.setattr(srv._ic, "chamar", lambda *a, **k: {"status_http": 200, "resposta": {"dados": "{}"}})
    oid = cont["oid"]
    va = seed.db.integra_vinculados.find_one({"office_id": oid, "documento": DOC_A})
    est = {"cnpj_autor": "11444777000161"}
    loop.run_until_complete(srv._ic_executar(cont["ctx"], est, "pgdasd_ultima", DOC_A, {}, va))
    loop.run_until_complete(srv._ic_executar(cont["ctx"], est, "dctfweb_recibo", DOC_B, {}))  # avulsa: liga ao vinculado B
    la = seed.db.integra_contador_log.find_one({"office_id": oid, "servico": "pgdasd_ultima"})
    lb = seed.db.integra_contador_log.find_one({"office_id": oid, "servico": "dctfweb_recibo"})
    assert la["vinc_id"] == va["vinc_id"] and la["client_id"] == cont["cids"]["TEST_ Alfa Ltda"] and la["doc_hash"] == srv._ic_doc_hash(DOC_A)
    assert lb["client_id"] == cont["cids"]["TEST_ Beta Ltda"] and lb["doc_hash"] == srv._ic_doc_hash(DOC_B) and la["contribuinte"] == lb["contribuinte"] == "0181"
    assert DOC_A not in str(la) and srv._ic_doc_hash("11.222.333/0001-81") == srv._ic_doc_hash(DOC_A)
    # log antigo só com doc_hash (de /chamar) também aparece no cliente certo
    seed.db.integra_contador_log.insert_one({"office_id": oid, "user_id": cont["uid"], "servico": "caixa_postal", "contribuinte": "0181",
                                             "doc_hash": srv._ic_doc_hash(DOC_A), "status_http": 200, "em": dt.datetime.now(dt.timezone.utc)})
    hoje = dt.date.today().isoformat()
    ra = requests.get(f"{API}/office/crm/relatorio?client_id={cont['cids']['TEST_ Alfa Ltda']}&de={hoje}&ate={hoje}", headers=cont["h"]).json()
    rb = requests.get(f"{API}/office/crm/relatorio?client_id={cont['cids']['TEST_ Beta Ltda']}&de={hoje}&ate={hoje}", headers=cont["h"]).json()
    ca = [a["titulo"] for a in ra["atos"] if a["tipo"].startswith("Consulta no e-CAC")]
    cb = [a["titulo"] for a in rb["atos"] if a["tipo"].startswith("Consulta no e-CAC")]
    assert len(ca) == 2 and any("PGDAS-D" in t for t in ca) and not any("DCTFWeb" in t for t in ca), ca
    assert len(cb) == 1 and "DCTFWeb" in cb[0], cb


# ---- WhatsApp com Z-API falsa
def test_whatsapp_envio_com_zapi_falsa(cont, srv, loop, monkeypatch):
    cid = cont["cids"]["TEST_ Gama SemVinc"]  # já tem WhatsApp (11) 98765-4321
    chamadas = []

    async def call(o, method, path, body=None, creds=None):
        chamadas.append((path, body))
        return {"messageId": f"TEST_{uuid.uuid4().hex[:8]}"}
    monkeypatch.setattr(srv, "_wa_creds", lambda o: ("inst", "tok", ""))
    monkeypatch.setattr(srv, "_wa_call", call)
    out = loop.run_until_complete(srv.crm_relatorio_whatsapp(srv.RelEnvioIn(client_id=cid), ctx=cont["ctx"]))
    assert out == {"ok": True, "para": "4321"}
    assert [c[0] for c in chamadas] == ["/send-document/pdf"]  # PDF com o texto na legenda
    assert chamadas[0][1]["phone"] == "5511987654321" and "relatório de acompanhamento" in chamadas[0][1]["caption"]
    assert chamadas[0][1]["document"].startswith("data:application/pdf;base64,JVBER")
    oid = cont["oid"]
    assert seed.db.office_wa_msgs.count_documents({"office_id": oid, "phone": "5511987654321", "de_mim": True}) == 1
    cv = seed.db.office_wa_conversas.find_one({"office_id": oid, "phone": "5511987654321"})
    assert cv and cv["client_id"] == cid and "Relatório" in cv["ultima"]
    assert seed.db.office_crm_contatos.count_documents({"office_id": oid, "client_id": cid, "tipo": "sistema", "texto": {"$regex": "WhatsApp"}}) == 1
