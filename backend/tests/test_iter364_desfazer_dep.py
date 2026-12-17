# Iter364: retest dos fixes do iter363 — desfazer com dependência (TH-03) e CNIS desfeito fora de 'originais' (Restaurar/Limpar)
# Reaproveita helpers do test_iter363 (leituras plantadas, sem IA). Usa /tmp/iter336.json.
import uuid

import requests

from test_iter363_tempo_historico import API, H, MADE, OID, _caso, _desf, _get, _per, _up, db, limpeza  # noqa: F401


def _ppp_laudo():
    _, cid = _caso("Dep")
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
        {"pid": "e1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST Metal Z", "tipo": "comum"}]))
    p = _up(cid, "ppp", {"empregador": "TEST Metal Z", "periodos": [{"inicio": "01/01/2003", "fim": "31/12/2005", "especial": True, "grau": "25"}]})
    requests.post(f"{API}/casos/{cid}/tempo-docs/{p}/ler", headers=H, timeout=60)
    lid = _up(cid, "laudo", {"deficiencia": True, "grau": "leve", "inicio": "01/01/2001"})
    d = requests.post(f"{API}/casos/{cid}/tempo-docs/{lid}/ler", headers=H, timeout=60).json()["periodos"]
    hs = {h["documento"]: h["hid"] for h in d["historico"]}
    assert "PPP" in hs and len(hs) == 2, d["historico"]
    return cid, hs["PPP"], [v for k, v in hs.items() if k != "PPP"][0], d


# Mais antigo (PPP) com mais novo ativo (laudo) nos mesmos pids -> 409 TH-03, sem mudar nada
class TestDependencia:
    def test_antigo_409_th03(self):
        cid, ppp, laudo, antes = _ppp_laudo()
        r = _desf(cid, ppp)
        assert r.status_code == 409, r.text
        det = r.json()["detail"]
        assert det["codigo"] == "TH-03" and "mais nova" in det["texto"], det
        d = _get(cid)
        assert [(x["pid"], x["inicio"], x["fim"]) for x in d["periodos"]] == [(x["pid"], x["inicio"], x["fim"]) for x in antes["periodos"]]
        assert not any(h.get("desfeito") for h in d["historico"])

    def test_novo_depois_antigo_restaura(self):
        cid, ppp, laudo, _ = _ppp_laudo()
        r1 = _desf(cid, laudo)
        assert r1.status_code == 200, r1.text
        assert all(not x.get("deficiencia") for x in r1.json()["periodos"])
        assert len(r1.json()["periodos"]) == 3
        r2 = _desf(cid, ppp)
        assert r2.status_code == 200, r2.text
        d = _get(cid)
        assert [(x["inicio"], x["fim"], x["tipo"], bool(x.get("deficiencia"))) for x in d["periodos"]] == [("2000-01-01", "2010-12-31", "comum", False)]
        assert all(h["desfeito"] for h in d["historico"])
        assert _desf(cid, ppp).json()["detail"]["codigo"] == "TH-02"


# CNIS desfeito: Limpar (restaurar sem pid) não traz os vínculos de volta; GET não reimporta
class TestCNISOriginais:
    def test_cnis_desfeito_limpar(self):
        cli, cid = _caso("CNIS orig")
        did = f"TEST_cnis_{uuid.uuid4().hex[:8]}"
        MADE["cnis"].append(did)
        db.office_client_cnis.insert_one({"office_id": OID, "client_id": cli, "doc_id": did, "leitura": {"nascimento": "10/10/1970", "vinculos": [
            {"seq": "1", "empregador": "TEST Alfa Ltda", "inicio": "01/02/2001", "fim": "31/12/2005", "remuneracoes": []},
            {"seq": "2", "empregador": "TEST Beta SA", "inicio": "01/01/2007", "fim": "31/12/2009", "remuneracoes": []}]}})
        d = _get(cid)
        assert len(d["periodos"]) == 2 and len(d["originais_ids"]) == 2
        h = [x for x in d["historico"] if x["documento"] == "CNIS"][0]
        d2 = _desf(cid, h["hid"]).json()
        assert d2["periodos"] == [] and d2["originais_ids"] == []
        r = requests.post(f"{API}/casos/{cid}/periodos/restaurar", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["periodos"] == []
        d3 = _get(cid)
        assert d3["periodos"] == [] and d3["historico"][0]["desfeito"] is True
