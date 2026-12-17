# Iter363: Histórico das mudanças do tempo por documento (casos_periodos.historico) + desfazer
# POST /api/casos/{id}/periodos/historico/{hid}/desfazer. Leituras plantadas (sem IA). Usa /tmp/iter336.json.
import json
import os
import re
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
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": f"TEST_i363 {nome}"}, timeout=30).json()["client_id"]
    r = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"TEST_i363 {nome}"}, timeout=30)
    assert r.status_code == 200, r.text
    MADE["casos"].append(r.json()["case_id"])
    MADE["clis"].append(cli)
    return cli, r.json()["case_id"]


def _up(cid, kind, lt):
    r = requests.post(f"{API}/casos/{cid}/documentos", headers=H, data={"kind": kind},
                      files={"file": (f"TEST_{kind}_{uuid.uuid4().hex[:4]}.pdf", PDF, "application/pdf")}, timeout=60)
    assert r.status_code == 200, r.text
    did = r.json()["doc_id"]
    MADE["docs"].append(did)
    db.office_client_docs.update_one({"doc_id": did}, {"$set": {"leitura_tempo": lt}})
    return did


def _per(p, alvo=""):
    return {"modo": "periodos", "periodos": p, "tempo_direto_dias": 0, "nascimento": "1970-01-01", "sexo": "M", "deficiencia_alvo": alvo}


def _get(cid):
    r = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _desf(cid, hid, h=H):
    return requests.post(f"{API}/casos/{cid}/periodos/historico/{hid}/desfazer", headers=h, timeout=30)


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
def ppp_caso():
    cli, cid = _caso("PPP hist")
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
        {"pid": "m1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST Metal X Ltda", "tipo": "comum"}]))
    assert r.status_code == 200, r.text
    did = _up(cid, "ppp", {"empregador": "TEST Metal X", "periodos": [{"inicio": "01/01/2003", "fim": "31/12/2005", "especial": True, "grau": "25"}]})
    return cli, cid, did


# PPP: /ler cria 1 entrada no histórico; desfazer volta o vínculo original; 409; não reaplica
class TestHistPPP:
    def test_ler_cria_historico(self, ppp_caso):
        _, cid, did = ppp_caso
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        hist = r.json()["periodos"]["historico"]
        assert len(hist) == 1, hist
        h = hist[0]
        assert h["documento"] == "PPP" and h["desfeito"] is False
        assert re.match(r"^h[0-9a-f]{8}$", h["hid"])
        assert h["arquivo"].startswith("TEST_ppp") and h["quando"] and "especial" in h["texto"]
        assert "antes" not in h
        ps = r.json()["periodos"]["periodos"]
        assert len(ps) == 3 and set(h["pids"]) == {p["pid"] for p in ps}
        assert "m1" in h["pids"]

    def test_desfazer_restaura(self, ppp_caso):
        _, cid, _ = ppp_caso
        hid = _get(cid)["historico"][0]["hid"]
        r = _desf(cid, hid)
        assert r.status_code == 200, r.text
        d = r.json()
        assert [(p["pid"], p["inicio"], p["fim"], p["tipo"]) for p in d["periodos"]] == [("m1", "2000-01-01", "2010-12-31", "comum")]
        assert d["historico"][0]["desfeito"] is True

    def test_desfazer_409(self, ppp_caso):
        _, cid, _ = ppp_caso
        hid = _get(cid)["historico"][0]["hid"]
        r = _desf(cid, hid)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "TH-02"

    def test_nao_reaplica(self, ppp_caso):
        _, cid, _ = ppp_caso
        d = _get(cid)
        assert len(d["periodos"]) == 1 and d["periodos"][0]["tipo"] == "comum"
        assert len(d["historico"]) == 1
        d = _get(cid)
        assert len(d["periodos"]) == 1

    def test_hid_desconhecido_404(self, ppp_caso):
        r = _desf(ppp_caso[1], "h00000000")
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "TH-01"

    def test_hid_invalido_422(self, ppp_caso):
        assert _desf(ppp_caso[1], "xyz").status_code == 422

    def test_sem_auth(self, ppp_caso):
        hid = _get(ppp_caso[1])["historico"][0]["hid"]
        assert requests.post(f"{API}/casos/{ppp_caso[1]}/periodos/historico/{hid}/desfazer", timeout=30).status_code in (401, 403)

    def test_outro_escritorio_404(self, ppp_caso):
        HO = {"Authorization": f"Bearer {ST['outro']['token']}"}
        hid = _get(ppp_caso[1])["historico"][0]["hid"]
        assert _desf(ppp_caso[1], hid, HO).status_code in (403, 404)


# laudo: desfazer devolve deficiência e deficiencia_alvo de antes
class TestHistLaudo:
    def test_laudo_desfazer(self):
        _, cid = _caso("Laudo hist")
        requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
            {"pid": "a1", "inicio": "2000-01-01", "fim": "2003-12-31", "empresa": "TEST A", "tipo": "comum"},
            {"pid": "a2", "inicio": "2005-01-01", "fim": "2012-12-31", "empresa": "TEST B", "tipo": "comum"}], alvo=""))
        did = _up(cid, "laudo", {"deficiencia": True, "grau": "grave", "inicio": "01/06/2006"})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()["periodos"]
        assert d["deficiencia_alvo"] == "grave"
        h = d["historico"][0]
        assert h["documento"] == "Laudo" or "audo" in h["documento"], h
        assert h["pids"] == ["a2"], h
        d2 = _desf(cid, h["hid"]).json()
        assert d2["deficiencia_alvo"] == ""
        by = {p["pid"]: p for p in d2["periodos"]}
        assert by["a2"]["deficiencia"] == "" and by["a2"].get("def_inicio", "") == ""
        assert set(by) == {"a1", "a2"}


# CNIS auto-sync: entrada 'CNIS'; desfazer tira os vínculos do CNIS
class TestHistCNIS:
    def test_cnis_desfazer(self):
        cli, cid = _caso("CNIS hist")
        did = f"TEST_cnis_{uuid.uuid4().hex[:8]}"
        MADE["cnis"].append(did)
        db.office_client_cnis.insert_one({"office_id": OID, "client_id": cli, "doc_id": did, "leitura": {"nascimento": "10/10/1970", "vinculos": [
            {"seq": "1", "empregador": "TEST Alfa Ltda", "inicio": "01/02/2001", "fim": "31/12/2005", "remuneracoes": [{"competencia": "01/2005", "valor": 2000.0}]},
            {"seq": "2", "empregador": "TEST Beta SA", "inicio": "01/01/2007", "fim": "31/12/2009", "remuneracoes": []}]}})
        d = _get(cid)
        assert len(d["periodos"]) == 2
        hs = [h for h in d["historico"] if h["documento"] == "CNIS"]
        assert len(hs) == 1 and set(hs[0]["pids"]) == {p["pid"] for p in d["periodos"]}
        d2 = _desf(cid, hs[0]["hid"]).json()
        assert d2["periodos"] == []
        d3 = _get(cid)
        assert d3["periodos"] == [] and d3["historico"][0]["desfeito"] is True


# Encadeado: PPP e depois laudo; desfazer o PPP e depois o laudo não pode trazer de volta os pedaços do PPP
class TestHistEncadeado:
    def test_ppp_laudo_desfaz_ordem_antiga(self):
        _, cid = _caso("Encadeado")
        requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
            {"pid": "e1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST Metal Z", "tipo": "comum"}]))
        p = _up(cid, "ppp", {"empregador": "TEST Metal Z", "periodos": [{"inicio": "01/01/2003", "fim": "31/12/2005", "especial": True, "grau": "25"}]})
        requests.post(f"{API}/casos/{cid}/tempo-docs/{p}/ler", headers=H, timeout=60)
        lid = _up(cid, "laudo", {"deficiencia": True, "grau": "leve", "inicio": "01/01/2001"})
        d = requests.post(f"{API}/casos/{cid}/tempo-docs/{lid}/ler", headers=H, timeout=60).json()["periodos"]
        hs = {h["documento"]: h["hid"] for h in d["historico"]}
        assert len(d["periodos"]) == 3
        r = _desf(cid, hs["PPP"])  # iter364: antigo com mais novo ativo nos mesmos pids -> 409 TH-03
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TH-03", r.text
        _desf(cid, [v for k, v in hs.items() if k != "PPP"][0])
        d2 = _desf(cid, hs["PPP"]).json()
        print("after both undos:", [(x["pid"], x["inicio"], x["fim"], x["tipo"], x.get("deficiencia")) for x in d2["periodos"]])
        assert [(x["inicio"], x["fim"], x["tipo"]) for x in d2["periodos"]] == [("2000-01-01", "2010-12-31", "comum")], d2["periodos"]
