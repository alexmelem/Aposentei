"""Iter279: CRM do contador — obrigações do mês, agenda de vencimentos, rotinas, relatórios (JSON/PDF/e-mail/mensais) e gates CC-01/402."""
import datetime as dt
import os
import sys
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

COLS = ("office_obrigacoes", "office_crm_rotinas", "office_crm_tarefas", "office_crm_contatos", "office_clients", "office_crm_fechamentos")


def _office(kind, crm=True):
    uid, tok = seed.criar_usuario(f"TEST_ Iter279 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter279 {kind}", "kind": kind}, headers=h)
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
def cont():
    uid, h, oid = _office("contabil")
    yield {"h": h, "oid": oid, "uid": uid}
    _cleanup(uid, oid)


@pytest.fixture(scope="module")
def clientes(cont):
    h = cont["h"]
    out = {}
    for nome, area, etapa, email in (("TEST_ Simples", "Simples Nacional", "analise", "teste279@exemplo.com"),
                                     ("TEST_ Presumido", "Lucro Presumido", "ativo", ""),
                                     ("TEST_ Prospect", "Simples Nacional", "triagem", ""),
                                     ("TEST_ SemRegime", "Outra", "analise", "")):
        r = requests.post(f"{API}/office/crm/clientes", json={"name": nome, "etapa": etapa, "area": area, "email": email}, headers=h)
        assert r.status_code in (200, 201), r.text
        out[nome] = r.json()["client_id"]
    return out


# ---- estado / ficha
def test_estado_tipo_contabil(cont):
    r = requests.get(f"{API}/office/crm/estado", headers=cont["h"])
    assert r.status_code == 200 and r.json()["tipo"] == "contabil" and r.json()["ativo"] is True


def test_patch_porte_funcionarios_e_ficha(cont, clientes):
    cid = clientes["TEST_ Simples"]
    r = requests.patch(f"{API}/office/crm/clientes/{cid}", json={"porte": "ME", "tem_funcionarios": True}, headers=cont["h"])
    assert r.status_code == 200, r.text
    assert requests.patch(f"{API}/office/crm/clientes/{cid}", json={"porte": "XYZ"}, headers=cont["h"]).status_code == 422
    j = requests.get(f"{API}/office/crm/clientes/{cid}", headers=cont["h"]).json()
    assert j.get("tipo") == "contabil", list(j)
    assert "Lucro Presumido" in j.get("regimes", []) and j.get("portes") == ["MEI", "ME", "EPP", "Demais"]
    assert j["cliente"]["porte"] == "ME" and j["cliente"]["tem_funcionarios"] is True


# ---- obrigações
def test_obrigacoes_simples_com_func(cont, clientes):
    cid = clientes["TEST_ Simples"]
    r = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=cont["h"])
    assert r.status_code == 200, r.text
    j = r.json()
    ch = sorted(o["chave"] for o in j["obrigacoes"])
    assert ch == sorted(["das", "pgdasd", "esocial", "dctfweb", "darf_prev", "fgts", "caixa_postal"]), ch
    venc = {o["chave"]: o["vencimento"] for o in j["obrigacoes"]}
    assert venc["das"] == "2026-12-21"  # 20/12/2026 domingo -> prorroga
    assert venc["fgts"] == "2026-12-18"  # antecipa
    assert venc["esocial"] == "2026-12-15" and venc["caixa_postal"] == "2026-12-10"
    # idempotente
    j2 = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=cont["h"]).json()
    assert [o["ob_id"] for o in j2["obrigacoes"]] == [o["ob_id"] for o in j["obrigacoes"]]
    assert seed.db.office_obrigacoes.count_documents({"office_id": cont["oid"], "client_id": cid, "competencia": "11/2026"}) == 7


def test_obrigacoes_presumido_trimestre(cont, clientes):
    cid = clientes["TEST_ Presumido"]
    ch12 = sorted(o["chave"] for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-12&client_id={cid}", headers=cont["h"]).json()["obrigacoes"])
    assert ch12 == sorted(["reinf", "pis_cofins", "irpj_csll", "caixa_postal", "cbs_ibs_teste", "icms", "iss"]), ch12
    ch11 = sorted(o["chave"] for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=cont["h"]).json()["obrigacoes"])
    assert ch11 == sorted(["reinf", "pis_cofins", "caixa_postal", "cbs_ibs_teste", "icms", "iss"]), ch11


def test_obrigacoes_cliente_novo_sem_competencia_antiga(cont, clientes):
    j = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-10", headers=cont["h"]).json()
    assert j["obrigacoes"] == [], [o["chave"] for o in j["obrigacoes"]]


def test_obrigacoes_carteira_exclui_prospect_e_conta_sem_regime(cont, clientes):
    j = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11", headers=cont["h"]).json()
    cids = {o["client_id"] for o in j["obrigacoes"]}
    assert clientes["TEST_ Prospect"] not in cids and clientes["TEST_ SemRegime"] not in cids
    assert j["sem_regime"] >= 1
    assert set(j["resumo"]) == {"pendente", "atrasada", "feito", "dispensado"}


def test_obrigacao_feito_e_historico(cont, clientes):
    cid = clientes["TEST_ Simples"]
    obs = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=cont["h"]).json()["obrigacoes"]
    ob = next(o for o in obs if o["chave"] == "das")
    r = requests.patch(f"{API}/office/crm/obrigacoes/{ob['ob_id']}", json={"status": "feito", "nota": "TEST_ nota"}, headers=cont["h"])
    assert r.status_code == 200, r.text
    d = seed.db.office_obrigacoes.find_one({"ob_id": ob["ob_id"]})
    assert d["status"] == "feito" and d["feito_em"] and d["feito_por"] == cont["uid"] and d["nota"] == "TEST_ nota"
    assert seed.db.office_crm_contatos.count_documents({"office_id": cont["oid"], "client_id": cid, "tipo": "sistema", "texto": {"$regex": "DAS"}}) >= 1
    assert requests.patch(f"{API}/office/crm/obrigacoes/{ob['ob_id']}", json={"status": "xx"}, headers=cont["h"]).status_code == 422


def test_obrigacao_mudar_funcionarios_dispensa_e_reativa(cont, clientes):
    cid, h = clientes["TEST_ Simples"], cont["h"]
    assert requests.patch(f"{API}/office/crm/clientes/{cid}", json={"tem_funcionarios": False}, headers=h).status_code == 200
    obs = {o["chave"]: o for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=h).json()["obrigacoes"]}
    assert obs["esocial"]["status"] == "dispensado" and obs["esocial"]["nota"]
    assert obs["das"]["status"] == "feito"  # feito não é mexido
    assert requests.patch(f"{API}/office/crm/clientes/{cid}", json={"tem_funcionarios": True}, headers=h).status_code == 200
    obs = {o["chave"]: o for o in requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11&client_id={cid}", headers=h).json()["obrigacoes"]}
    assert obs["esocial"]["status"] in ("pendente", "atrasada")


def test_obrigacao_outro_escritorio_404(cont, clientes):
    uid2, h2, oid2 = _office("contabil")
    try:
        ob = seed.db.office_obrigacoes.find_one({"office_id": cont["oid"]}, {"ob_id": 1})
        assert requests.patch(f"{API}/office/crm/obrigacoes/{ob['ob_id']}", json={"status": "feito"}, headers=h2).status_code == 404
    finally:
        _cleanup(uid2, oid2)


# ---- agenda
def test_agenda(cont, clientes):
    for d in (7, 15, 30):
        r = requests.get(f"{API}/office/crm/agenda?dias={d}", headers=cont["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        lim = (dt.date.today() + dt.timedelta(days=d)).isoformat()
        assert all(x["data"] <= lim for x in j["dias"])
        assert isinstance(j["atrasadas"], int)
        hoje = dt.date.today().isoformat()
        assert all(x["atrasado"] == (x["data"] < hoje) and x["hoje"] == (x["data"] == hoje) for x in j["dias"])
        assert all(i["status"] in ("pendente", "atrasada") for x in j["dias"] for i in x["itens"])


# ---- rotinas
def test_rotinas_crud_e_tarefas(cont, clientes):
    h = cont["h"]
    assert requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ x", "dia": 29, "categoria": "prazo"}, headers=h).status_code == 422
    assert requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ x", "dia": 5, "categoria": "zzz"}, headers=h).status_code == 422
    r = requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ Pedir extratos", "dia": 28, "categoria": "prazo"}, headers=h)
    assert r.status_code == 200, r.text
    rid, n = r.json()["rotina_id"], r.json()["criadas"]
    assert n == 2, n  # Simples + Presumido (carteira com regime)
    assert seed.db.office_crm_tarefas.count_documents({"office_id": cont["oid"], "rotina_id": rid}) == 2
    r2 = requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ Só presumido", "dia": 28, "categoria": "audiencia", "regime": "Lucro Presumido"}, headers=h)
    assert r2.status_code == 200 and r2.json()["criadas"] == 1
    r3 = requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ Cliente", "dia": 28, "categoria": "outro", "client_id": clientes["TEST_ Simples"]}, headers=h)
    assert r3.status_code == 200 and r3.json()["criadas"] == 1
    lst = requests.get(f"{API}/office/crm/rotinas", headers=h).json()
    assert {x["rotina_id"] for x in lst["rotinas"]} >= {rid, r2.json()["rotina_id"], r3.json()["rotina_id"]}
    assert "peticao" in lst["categorias"]
    assert requests.delete(f"{API}/office/crm/rotinas/{rid}", headers=h).status_code == 200
    assert requests.delete(f"{API}/office/crm/rotinas/{rid}", headers=h).status_code == 404
    assert rid not in {x["rotina_id"] for x in requests.get(f"{API}/office/crm/rotinas", headers=h).json()["rotinas"]}
    assert seed.db.office_crm_rotinas.find_one({"rotina_id": rid})["apagada_em"] is not None


def test_rotinas_sem_duplicar(cont, clientes):
    import asyncio
    import server
    antes = seed.db.office_crm_tarefas.count_documents({"office_id": cont["oid"], "rotina_id": {"$exists": True}})
    assert antes > 0
    n = asyncio.run(server._rotinas_gerar(cont["oid"]))  # o loop mensal chama de novo: não pode duplicar
    assert n == 0
    assert seed.db.office_crm_tarefas.count_documents({"office_id": cont["oid"], "rotina_id": {"$exists": True}}) == antes


# ---- relatório
def test_relatorio_json(cont, clientes):
    cid = clientes["TEST_ Simples"]
    hoje = dt.date.today()
    r = requests.get(f"{API}/office/crm/relatorio?client_id={cid}&de={hoje.replace(day=1).isoformat()}&ate={hoje.isoformat()}", headers=cont["h"])
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j) >= {"cliente", "periodo", "obrigacoes", "atos", "pendencias", "resumo"}
    tipos = [a["tipo"] for a in j["atos"]]
    assert "Obrigação entregue" in tipos, tipos
    assert all("cliente" in p for p in j["pendencias"])
    assert any(p["cliente"] for p in j["pendencias"])  # rotina categoria 'prazo' (documentos do cliente)
    assert j["resumo"]["feitos"] == len(j["atos"])
    # padrão = mês passado
    j2 = requests.get(f"{API}/office/crm/relatorio?client_id={cid}", headers=cont["h"]).json()
    assert j2["periodo"]["de_iso"] == "2026-11-01" and j2["periodo"]["ate_iso"] == "2026-11-30"


def test_relatorio_periodo_invalido(cont, clientes):
    cid = clientes["TEST_ Simples"]
    assert requests.get(f"{API}/office/crm/relatorio?client_id={cid}&de=2026-12-10&ate=2026-12-01", headers=cont["h"]).status_code == 422
    assert requests.get(f"{API}/office/crm/relatorio?client_id={cid}&de=2025-01-01&ate=2026-06-01", headers=cont["h"]).status_code == 422
    assert requests.get(f"{API}/office/crm/relatorio?client_id=nao_existe", headers=cont["h"]).status_code == 404


def test_relatorio_pdf_versoes(cont, clientes):
    cid = clientes["TEST_ Simples"]
    hoje = dt.date.today()
    q = f"client_id={cid}&de={hoje.replace(day=1).isoformat()}&ate={hoje.isoformat()}"
    for v in ("cliente", "escritorio"):
        r = requests.get(f"{API}/office/crm/relatorio/pdf?{q}&versao={v}", headers=cont["h"])
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF", (v, r.status_code)
    tok = cont["h"]["Authorization"].split()[1]
    r = requests.get(f"{API}/office/crm/relatorio/pdf?{q}&versao=cliente&token={tok}")
    assert r.status_code == 200 and r.content[:4] == b"%PDF", r.status_code


def test_relatorio_paragrafos_cliente_sem_internos():
    import rotina_contabil as rot
    r = {"cliente": {"nome": "X", "regime": "Simples Nacional"}, "periodo": {"de": "01/11/2026", "ate": "30/11/2026"},
         "resumo": {"feitos": 0, "pendentes": 1, "atrasadas": 0},
         "obrigacoes": [{"nome": "DAS", "competencia": "11/2026", "vencimento_br": "21/12/2026", "status": "feito", "feito_em_br": "14/12/2026", "responsavel_nome": "Fulano RESP", "nota": "NOTA INTERNA"}],
         "atos": [], "pendencias": [{"texto": "interna", "cliente": False}, {"texto": "do cliente", "cliente": True}]}
    cli = "\n".join(rot.paragrafos(r, "cliente"))
    esc = "\n".join(rot.paragrafos(r, "escritorio"))
    assert "Fulano RESP" not in cli and "NOTA INTERNA" not in cli and "interna" not in cli.replace("do cliente", "")
    assert "Fulano RESP" in esc and "NOTA INTERNA" in esc
    assert "Nenhum no período" in cli, "lista de atos vazia deveria mostrar 'Nenhum no período'"


def test_relatorio_enviar(cont, clientes):
    r = requests.post(f"{API}/office/crm/relatorio/enviar", json={"client_id": clientes["TEST_ Presumido"]}, headers=cont["h"])
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CC-03", r.text
    r = requests.post(f"{API}/office/crm/relatorio/enviar", json={"client_id": clientes["TEST_ Simples"]}, headers=cont["h"])
    assert r.status_code == 200 and r.json()["para"] == "teste279@exemplo.com", r.text


def test_relatorios_mensais(cont, clientes):
    j = requests.get(f"{API}/office/crm/relatorios/mensais", headers=cont["h"]).json()
    ids = {c["client_id"] for c in j["clientes"]}
    assert clientes["TEST_ Simples"] in ids and clientes["TEST_ Prospect"] not in ids
    assert isinstance(j["fechamentos"], list)


# ---- gates
def test_gate_escritorio_403_e_sem_crm_402():
    uid, h, oid = _office("escritorio")
    uid2, h2, oid2 = _office("contabil", crm=False)
    try:
        assert requests.get(f"{API}/office/crm/estado", headers=h).json()["tipo"] == "escritorio"
        for path in ("obrigacoes", "agenda", "rotinas", "relatorios/mensais", "relatorio?client_id=x"):
            r = requests.get(f"{API}/office/crm/{path}", headers=h)
            assert r.status_code == 403 and r.json()["detail"]["codigo"] == "CC-01", (path, r.status_code)
            assert requests.get(f"{API}/office/crm/{path}", headers=h2).status_code == 402, path
        assert requests.post(f"{API}/office/crm/rotinas", json={"titulo": "TEST_ x", "dia": 5, "categoria": "prazo"}, headers=h).status_code == 403
        assert requests.patch(f"{API}/office/crm/obrigacoes/ob_x", json={"status": "feito"}, headers=h).status_code == 403
    finally:
        _cleanup(uid, oid)
        _cleanup(uid2, oid2)
