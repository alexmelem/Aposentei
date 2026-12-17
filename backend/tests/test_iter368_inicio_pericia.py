# Iter368: Início do escritório (pendências hoje/amanhã, PDF panorama), perícia/prorrogação no calendário via PUT incapacidade,
# auxílio-acidente com média até a data do acidente (salários) + bloco no PDF da invalidez. Usa /tmp/iter336.json. Sem IA.
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pypdf
import requests

from test_iter363_tempo_historico import API, H, OID, ST, _caso, _get, _per, db, limpeza  # noqa: F401

HA = {"Authorization": f"Bearer {ST['apoio']['token']}"}
TZ = ZoneInfo("America/Sao_Paulo")
HOJE = datetime.now(TZ).date()
AG = []


def _inc(cid, **kw):
    body = {"total_permanente": False, "temporaria": False, "sequela": False, "acidente_data": "", "categoria": "", "inicio": "",
            "pericia_data": "", "pericia_hora": "", "dcb": "", "acidente_trabalho": False, "doenca_grave": False, "ajuda_terceiro": False, "desempregado": False, **kw}
    return requests.put(f"{API}/casos/{cid}/periodos/incapacidade", headers=H, timeout=30, json=body)


def _ag(cid, kind):
    return list(db.office_agenda.find({"office_id": OID, "ref": f"{kind}:{cid}"}, {"_id": 0}))


def _novo(nome):
    cli, cid = _caso(f"i368 {nome}")
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30,
                     json=_per([{"pid": "v1", "inicio": "2015-01-01", "fim": "2024-06-30", "empresa": "TEST i368 Ltda", "tipo": "comum"}]))
    assert r.status_code == 200, r.text
    return cli, cid


def _pdf_txt(content):
    return "".join(pg.extract_text() or "" for pg in pypdf.PdfReader(io.BytesIO(content)).pages)


def teardown_module():
    db.office_agenda.delete_many({"office_id": OID, "ref": {"$regex": "^(pericia|prorrogacao):"}, "client_id": {"$regex": "^oc_"}, "titulo": {"$regex": "TEST_i363 i368"}})
    for a in AG:
        db.office_agenda.delete_one({"ag_id": a, "office_id": OID})


# Pendências de hoje e amanhã
class TestPendencias:
    def test_pendencias_hoje_amanha(self):
        cli, _ = _caso("i368 Pend")
        ids = []
        for d, hora, tit in ((HOJE, "10:00", "TEST_i368 hoje"), (HOJE + timedelta(days=1), "11:00", "TEST_i368 amanha"), (HOJE + timedelta(days=2), "09:00", "TEST_i368 depois")):
            a = f"ag_TEST{len(AG)}{OID[-4:]}"
            db.office_agenda.insert_one({"ag_id": a, "office_id": OID, "titulo": tit, "data": d.isoformat(), "hora": hora, "tipo": "prazo", "status": "marcado",
                                         "client_id": cli, "removido_em": None, "duracao_min": 60})
            AG.append(a)
            ids.append(a)
        a = f"ag_TESTx{OID[-4:]}"
        db.office_agenda.insert_one({"ag_id": a, "office_id": OID, "titulo": "TEST_i368 feito", "data": HOJE.isoformat(), "hora": "08:00", "tipo": "prazo", "status": "feito",
                                     "client_id": cli, "removido_em": None})
        AG.append(a)
        r = requests.get(f"{API}/office/pendencias", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        th = [x["titulo"] for x in j["hoje"]]
        ta = [x["titulo"] for x in j["amanha"]]
        assert "TEST_i368 hoje" in th and "TEST_i368 amanha" in ta, j
        assert "TEST_i368 depois" not in th + ta and "TEST_i368 feito" not in th, j
        x = next(x for x in j["hoje"] if x["titulo"] == "TEST_i368 hoje")
        assert x["cliente"] == "TEST_i363 i368 Pend" and x["tipo"] == "prazo" and x["hora"] == "10:00", x
        assert "_id" not in x

    def test_pendencias_apoio_e_sem_token(self):
        assert requests.get(f"{API}/office/pendencias", headers=HA, timeout=30).status_code == 200
        assert requests.get(f"{API}/office/pendencias", timeout=30).status_code in (401, 403)


# PDF do panorama geral
class TestPanorama:
    def test_link_e_pdf(self):
        r = requests.post(f"{API}/office/panorama/relatorio-link", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/office-panorama/pdf/"), url
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
        txt = _pdf_txt(p.content)
        assert "Panorama geral" in txt and "TEST_i336 Escritorio" in txt, txt[:500]

    def test_apoio_403(self):
        r = requests.post(f"{API}/office/panorama/relatorio-link", headers=HA, timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "PN-01", r.text

    def test_ticket_invalido_401(self):
        assert requests.get(f"{API}/office-panorama/pdf/abc.def.ghi", timeout=30).status_code == 401


# Perícia e prorrogação no calendário
class TestPericia:
    def test_cria_atualiza_remove(self):
        _, cid = _novo("Pericia")
        pd, dcb = (HOJE + timedelta(days=20)).isoformat(), (HOJE + timedelta(days=40)).isoformat()
        r = _inc(cid, temporaria=True, pericia_data=pd, pericia_hora="14:30", dcb=dcb)
        assert r.status_code == 200, r.text
        pe, pr = _ag(cid, "pericia"), _ag(cid, "prorrogacao")
        assert len(pe) == 1 and pe[0]["tipo"] == "pericia" and pe[0]["data"] == pd and pe[0]["hora"] == "14:30" and pe[0]["status"] == "marcado", pe
        assert "TEST_i363 i368 Pericia" in pe[0]["titulo"]
        assert len(pr) == 1 and pr[0]["tipo"] == "prazo" and pr[0]["data"] == (HOJE + timedelta(days=25)).isoformat(), pr
        # atualizar: mesma linha, sem duplicar
        pd2 = (HOJE + timedelta(days=21)).isoformat()
        _inc(cid, temporaria=True, pericia_data=pd2, pericia_hora="", dcb=(HOJE + timedelta(days=5)).isoformat())
        pe2, pr2 = _ag(cid, "pericia"), _ag(cid, "prorrogacao")
        assert len(pe2) == 1 and pe2[0]["ag_id"] == pe[0]["ag_id"] and pe2[0]["data"] == pd2 and pe2[0]["hora"] == "08:00", pe2
        assert len(pr2) == 1 and pr2[0]["data"] == HOJE.isoformat(), pr2  # dcb-15 no passado -> hoje
        # aparece nas pendências de hoje
        j = requests.get(f"{API}/office/pendencias", headers=H, timeout=30).json()
        assert any(x["ag_id"] == pr2[0]["ag_id"] for x in j["hoje"]), j
        # apagar datas -> removido_em
        _inc(cid, temporaria=True)
        assert all(x.get("removido_em") for x in _ag(cid, "pericia") + _ag(cid, "prorrogacao"))
        # nova data depois de removido -> cria um novo ativo (só 1 ativo)
        _inc(cid, temporaria=True, pericia_data=pd)
        assert len([x for x in _ag(cid, "pericia") if not x.get("removido_em")]) == 1

    def test_datas_invalidas_422(self):
        _, cid = _novo("PerInv")
        for kw in ({"pericia_data": "2026-02-30"}, {"dcb": "2026-13-01"}, {"pericia_data": "10/12/2026"}, {"pericia_hora": "25:00"}):
            r = _inc(cid, temporaria=True, **kw)
            assert r.status_code == 422, (kw, r.status_code, r.text[:200])
        assert _ag(cid, "pericia") == [] and _ag(cid, "prorrogacao") == []


# Auxílio-acidente: 50% da média até a data do acidente
class TestAuxAcidente:
    def _sal(self, cid):
        its = [{"sid": f"a{m}", "competencia": f"{m:02d}/2023", "valor": 2000, "empresa": "TEST i368 Ltda"} for m in range(1, 13)]
        its += [{"sid": f"b{m}", "competencia": f"{m:02d}/2024", "valor": 6000, "empresa": "TEST i368 Ltda"} for m in range(1, 7)]
        r = requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=30, json={"itens": its, "regra": "ec103"})
        assert r.status_code == 200, r.text

    def _acid(self, cid):
        r = requests.get(f"{API}/casos/{cid}/salarios", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        return next(x for x in r.json()["beneficios"]["outros"] if x["beneficio"] == "Auxílio-acidente")

    def test_valor_ate_acidente_e_pdf(self):
        _, cid = _novo("Acid")
        self._sal(cid)
        sem = self._acid(cid)
        assert sem["ate_acidente"] == "", sem
        assert _inc(cid, sequela=True, acidente_data="2024-01-10", categoria="empregado").status_code == 200
        a = self._acid(cid)
        assert a["ate_acidente"] == "2024-01-10", a
        assert abs(a["valor"] - 1000.0) < 0.01, a  # média dos 12 x 2000 antes de 01/2024
        assert a["valor"] < sem["valor"], (a, sem)
        regra = next(r for r in _get(cid)["resumo"]["regras"] if r.get("aux_acidente"))
        assert a["cumpre"] == regra["cumpre"] is True, (a, regra)
        url = requests.post(f"{API}/casos/{cid}/invalidez/relatorio-link", headers=H, timeout=30).json()["url"]
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 200
        txt = _pdf_txt(p.content)
        assert "AUXÍLIO-ACIDENTE" in txt.upper() and "10/01/2024" in txt and "1.000,00" in txt, txt[-1500:]

    def test_sem_sequela_sem_bloco_e_cumpre_falso(self):
        _, cid = _novo("AcidNS")
        self._sal(cid)
        _inc(cid, sequela=False, acidente_data="2024-01-10", categoria="individual")
        a = self._acid(cid)
        assert a["cumpre"] is False, a
        url = requests.post(f"{API}/casos/{cid}/invalidez/relatorio-link", headers=H, timeout=30).json()["url"]
        txt = _pdf_txt(requests.get(API[:-4] + url, timeout=60).content)
        assert "Como foi calculado" not in txt, txt[-800:]
