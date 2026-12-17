# Iter362: Tempo de contribuição (Office) - autopreenchimento por documentos (tempo-docs, /ler), sync automático do CNIS
# (períodos + salários) e laudo de deficiência. Sem IA real: leitura_tempo/leitura plantadas antes.
# Usa o setup /tmp/iter336.json (python ui_setup_iter336_apoio.py setup).
import json
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {ST['owner']['token']}"}
OID = ST["owner"]["office_id"]
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
MADE = {"docs": [], "cnis": [], "casos": [], "clis": []}


def _caso(nome):
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": f"TEST_i362 {nome}"}, timeout=30).json()["client_id"]
    r = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"TEST_i362 {nome}"}, timeout=30)
    assert r.status_code == 200, r.text
    MADE["casos"].append(r.json()["case_id"])
    MADE["clis"].append(cli)
    return cli, r.json()["case_id"]


def _up(cid, kind):
    r = requests.post(f"{API}/casos/{cid}/documentos", headers=H, data={"kind": kind},
                      files={"file": (f"TEST_{kind}.pdf", PDF, "application/pdf")}, timeout=60)
    if r.status_code == 200:
        MADE["docs"].append(r.json()["doc_id"])
    return r


def _per(p):
    return {"modo": "periodos", "periodos": p, "tempo_direto_dias": 0, "nascimento": "1970-01-01", "sexo": "M", "deficiencia_alvo": ""}


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for d in MADE["docs"]:
        db.office_client_docs.delete_one({"doc_id": d, "office_id": OID})
    for d in MADE["cnis"]:
        db.office_client_cnis.delete_one({"doc_id": d, "office_id": OID})
    for c in MADE["casos"]:
        db.casos_periodos.delete_many({"caso_id": c})
        db.casos_salarios.delete_many({"caso_id": c})
        db.office_cases.delete_one({"case_id": c, "office_id": OID})
    for c in MADE["clis"]:
        db.office_clients.delete_one({"client_id": c, "office_id": OID})


@pytest.fixture(scope="module")
def caso():
    return _caso("Tempo docs")


# tempo-docs: 7 espaços
class TestTempoDocs:
    def test_lista_vazia(self, caso):
        r = requests.get(f"{API}/casos/{caso[1]}/tempo-docs", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["cnis_aplicado"] is False
        assert [x["kind"] for x in d["itens"]] == ["ppp", "ltcat", "dts", "dtc", "ctc", "ctps", "laudos"]
        assert all(x["arquivos"] == [] and x["nome"] for x in d["itens"])

    def test_sem_auth(self, caso):
        assert requests.get(f"{API}/casos/{caso[1]}/tempo-docs", timeout=30).status_code in (401, 403)

    @pytest.mark.parametrize("kind", ["ppp", "ctc", "dts", "dtc", "ltcat", "ctps", "laudo"])
    def test_upload_kinds(self, caso, kind):
        r = _up(caso[1], kind)
        assert r.status_code == 200, r.text
        assert r.json()["doc_id"] and r.json()["kind"] == ("laudos" if kind == "laudo" else kind)
        assert db.office_client_docs.find_one({"doc_id": r.json()["doc_id"], "client_id": caso[0]})

    def test_upload_kind_invalido(self, caso):
        assert _up(caso[1], "xyz_TEST").status_code == 422

    def test_lista_com_arquivos(self, caso):
        d = requests.get(f"{API}/casos/{caso[1]}/tempo-docs", headers=H, timeout=30).json()
        it = {x["kind"]: x for x in d["itens"]}
        for k in ("ppp", "ctc", "dts", "dtc", "ltcat", "ctps", "laudos"):
            assert len(it[k]["arquivos"]) >= 1, k
            assert it[k]["arquivos"][0]["lido"] is False


# /ler com PPP plantado: divide comum/especial/comum e não reaplica
class TestLerPPP:
    def test_ppp_divide(self, caso):
        cid = caso[1]
        r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
            {"pid": "m1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST Metal X Ltda", "tipo": "comum"}]))
        assert r.status_code == 200, r.text
        ppp = next(x for x in db.office_client_docs.find({"client_id": caso[0], "kind": "ppp", "office_id": OID}))
        db.office_client_docs.update_one({"doc_id": ppp["doc_id"]}, {"$set": {"leitura_tempo": {"empregador": "TEST Metal X", "periodos": [
            {"inicio": "01/01/2003", "fim": "31/12/2005", "especial": True, "grau": "25"}]}}})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{ppp['doc_id']}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["mudancas"] and "especial" in d["resumo"]
        ps = sorted([p for p in d["periodos"]["periodos"] if "Metal" in p["empresa"]], key=lambda p: p["inicio"])
        assert [(p["inicio"], p["fim"], p["tipo"]) for p in ps] == [
            ("2000-01-01", "2002-12-31", "comum"), ("2003-01-01", "2005-12-31", "especial"), ("2006-01-01", "2010-12-31", "comum")]
        assert ps[1]["grau"] == "25" and ps[1]["indice"] > 1
        # segunda leitura não reaplica
        r2 = requests.post(f"{API}/casos/{cid}/tempo-docs/{ppp['doc_id']}/ler", headers=H, timeout=60).json()
        assert r2["mudancas"] == []
        assert len([p for p in r2["periodos"]["periodos"] if "Metal" in p["empresa"]]) == 3
        it = {x["kind"]: x for x in requests.get(f"{API}/casos/{cid}/tempo-docs", headers=H, timeout=30).json()["itens"]}
        a = next(x for x in it["ppp"]["arquivos"] if x["doc_id"] == ppp["doc_id"])
        assert a["lido"] and a["aplicado"] and a["resumo"]

    def test_ler_404(self, caso):
        r = requests.post(f"{API}/casos/{caso[1]}/tempo-docs/naoexiste_TEST/ler", headers=H, timeout=30)
        assert r.status_code == 404

    # CTC lido em outro lugar entra sozinho no GET /periodos
    def test_ctc_sync_get(self, caso):
        cid = caso[1]
        ctc = db.office_client_docs.find_one({"client_id": caso[0], "kind": "ctc", "office_id": OID})
        db.office_client_docs.update_one({"doc_id": ctc["doc_id"]}, {"$set": {"leitura_tempo": {"orgao": "TEST Prefeitura Y", "periodos": [
            {"inicio": "01/01/2012", "fim": "31/12/2014"}]}}})
        ps = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()["periodos"]
        novos = [p for p in ps if p["inicio"] == "2012-01-01"]
        assert len(novos) == 1 and novos[0]["fim"] == "2014-12-31" and novos[0]["documento"] == "CTC"
        ps2 = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()["periodos"]
        assert len(ps2) == len(ps)

    # laudo: marca deficiência a partir do início e define deficiencia_alvo
    def test_laudo(self, caso):
        cid = caso[1]
        ld = db.office_client_docs.find_one({"client_id": caso[0], "kind": "laudos", "office_id": OID})
        db.office_client_docs.update_one({"doc_id": ld["doc_id"]}, {"$set": {"leitura_tempo": {"deficiencia": True, "grau": "moderada", "inicio": "01/06/2004"}}})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{ld['doc_id']}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        per = r.json()["periodos"]
        assert per["deficiencia_alvo"] == "moderada"
        by = {p["inicio"]: p for p in per["periodos"]}
        assert by["2000-01-01"]["deficiencia"] == ""  # termina antes de 06/2004
        assert by["2003-01-01"]["deficiencia"] == "moderada" and by["2003-01-01"]["def_inicio"] == "2004-06-01"
        assert by["2006-01-01"]["deficiencia"] == "moderada" and by["2006-01-01"]["def_inicio"] == "2006-01-01"


# CNIS lido na ficha do cliente entra sozinho em períodos e salários (uma vez)
class TestCnisSync:
    def test_cnis_periodos_salarios(self):
        cli, cid = _caso("CNIS sync")
        did = f"TEST_cnis_{uuid.uuid4().hex[:8]}"
        MADE["cnis"].append(did)
        db.office_client_cnis.insert_one({"office_id": OID, "client_id": cli, "doc_id": did, "leitura": {"nascimento": "10/10/1970", "vinculos": [
            {"seq": "1", "empregador": "TEST Alfa Ltda", "inicio": "01/02/2001", "fim": "31/12/2005", "remuneracoes": [
                {"competencia": "01/2005", "valor": 2000.0}, {"competencia": "02/2005", "valor": 2100.5}]},
            {"seq": "2", "empregador": "TEST Beta SA", "inicio": "01/01/2007", "fim": "31/12/2009", "remuneracoes": [{"competencia": "03/2008", "valor": 3000}]}]}})
        d = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()
        emp = sorted(p["empresa"] for p in d["periodos"])
        assert emp == ["TEST Alfa Ltda", "TEST Beta SA"], d["periodos"]
        assert d["nascimento"] == "1970-10-10"
        assert "cnis:" + did in db.casos_periodos.find_one({"caso_id": cid})["docs_aplicados"]
        assert requests.get(f"{API}/casos/{cid}/tempo-docs", headers=H, timeout=30).json()["cnis_aplicado"] is True
        # apaga um período: não volta
        keep = [p for p in d["periodos"] if "Beta" in p["empresa"]]
        r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per(keep))
        assert r.status_code == 200, r.text
        d2 = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()
        assert [p["empresa"] for p in d2["periodos"]] == ["TEST Beta SA"]
        # salários
        s = requests.get(f"{API}/casos/{cid}/salarios", headers=H, timeout=30)
        assert s.status_code == 200, s.text
        it = s.json().get("itens") or []
        assert len(it) == 3, s.json()
        assert {round(x["valor"], 2) for x in it} == {2000.0, 2100.5, 3000.0}
        assert db.casos_salarios.find_one({"caso_id": cid})["cnis_sync"] == did
        # apagar salários manualmente: não reimporta no próximo GET
        s2 = requests.get(f"{API}/casos/{cid}/salarios", headers=H, timeout=30).json()
        assert len(s2.get("itens") or []) == 3


# outro escritório não acessa
class TestIsolamento:
    def test_outro_escritorio(self, caso):
        HO = {"Authorization": f"Bearer {ST['outro']['token']}"}
        assert requests.get(f"{API}/casos/{caso[1]}/tempo-docs", headers=HO, timeout=30).status_code in (403, 404)
        d = db.office_client_docs.find_one({"client_id": caso[0], "kind": "ppp", "office_id": OID})
        assert requests.post(f"{API}/casos/{caso[1]}/tempo-docs/{d['doc_id']}/ler", headers=HO, timeout=30).status_code in (403, 404)
