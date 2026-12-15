"""Iter299 (Especificação v6, etapa 2): motivos NFS-e, cancelamento/substituição (só validações, NUNCA chega à ACBr de produção:
o espaço usado nas notas não tem assinatura, então qualquer chamada que passe das validações para em 402 PL-01), status ACBr, metadados e agenda."""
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

CNPJ = "11222333000181"


def _novo(kind):
    uid, tok = seed.criar_usuario(f"TEST_ Iter299 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter299 {kind}", "kind": kind}, headers=h, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    for p, b in (("/me/private-ack", {}), ("/me/perfil-inicial", {"perfil": kind}), ("/me/consentimento-ia", {"aceito": True})):
        requests.post(f"{API}{p}", json=b, headers=h, timeout=30)
    return {"uid": uid, "oid": oid, "h": {**h, "X-Office-Id": oid}}


def _nota(oid, **kw):
    nid = f"nf_TEST_{uuid.uuid4().hex[:10]}"
    seed.db.nfse_notas.insert_one({"nf_id": nid, "office_id": oid, "referencia": nid, "cnpj": CNPJ, "status": "autorizada", "acbr_id": "TEST_acbr_fake",
                                   "chave_nfse": "TEST" + "1" * 46, "valor": 100.0, "descricao": "TEST_ servico", "tomador_nome": "TEST_ Tomador",
                                   "tomador_doc": "52998224725", **kw})
    return nid


@pytest.fixture(scope="module")
def contas():
    c = {"emp": _novo("empresa"), "outro": _novo("empresa")}
    yield c
    for x in c.values():
        for col in ("franquia_mes", "nfse_emitentes", "nfse_notas", "nfse_log", "nfse_eventos", "office_agenda", "acbr_downloads"):
            seed.db[col].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])
    seed.db.nfse_metadados.delete_many({"ibge": "9999990"})


# Motivos
def test_motivos(contas):
    r = requests.get(f"{API}/office/nfse/motivos", headers=contas["emp"]["h"], timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert [m["codigo"] for m in d["cancelamento"]] == ["1", "2", "9"]
    assert [m["codigo"] for m in d["substituicao"]] == ["01", "02", "03", "04", "05", "99"]


# Cancelamento: validações (nenhuma chega à ACBr)
class TestCancelar:
    def _post(self, c, nid, **b):
        return requests.post(f"{API}/office/nfse/notas/{nid}/cancelar", json={"motivo": "1", "justificativa": "TEST_ erro no valor da nota", **b}, headers=c["h"], timeout=30)

    def test_nf01_desconhecida(self, contas):
        r = self._post(contas["emp"], "nf_inexistente_xyz")
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "NF-01", r.text

    def test_nf01_outro_espaco(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["outro"], nid)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "NF-01", r.text

    def test_nf02_nao_autorizada(self, contas):
        nid = _nota(contas["emp"]["oid"], status="enviando")
        r = self._post(contas["emp"], nid)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-02", r.text

    def test_nf03_ja_cancelada(self, contas):
        nid = _nota(contas["emp"]["oid"], status="cancelada")
        r = self._post(contas["emp"], nid)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-03", r.text

    def test_nf08_motivo(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid, motivo="5")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-08", r.text

    def test_nf07_justificativa_curta(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid, justificativa="curta demais  ")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-07", r.text

    def test_nf16_repetida(self, contas):
        nid = _nota(contas["emp"]["oid"])
        rq = f"TEST_req_{uuid.uuid4().hex[:8]}"
        seed.db.nfse_requisicoes.insert_one({"_id": f"{contas['emp']['oid']}:{rq}"})
        r = self._post(contas["emp"], nid, requisicao_id=rq)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-16", r.text

    def test_valido_para_sem_assinatura(self, contas):
        """Passa das validações e para antes da ACBr (402 PL-01 sem assinatura); a nota continua autorizada."""
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid)
        assert r.status_code == 402, r.text
        assert seed.db.nfse_notas.find_one({"nf_id": nid})["status"] == "autorizada"


# Substituição: validações e prévia
class TestSubstituir:
    def _post(self, c, nid, **b):
        return requests.post(f"{API}/office/nfse/notas/{nid}/substituir", json={"motivo": "01", **b}, headers=c["h"], timeout=30)

    def test_nf12_sem_chave(self, contas):
        nid = _nota(contas["emp"]["oid"], chave_nfse=None)
        r = self._post(contas["emp"], nid, valor=150)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-12", r.text

    def test_nf13_sem_mudanca(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid, valor=100.0, tomador_nome="TEST_ Tomador")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-13", r.text

    def test_nf09_motivo99_curto(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid, motivo="99", descricao="curto", valor=150)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-09", r.text

    def test_nf04_ja_substituida(self, contas):
        nid = _nota(contas["emp"]["oid"], substituida_por="nf_outra")
        r = self._post(contas["emp"], nid, valor=150)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-04", r.text

    def test_previa_mudou(self, contas):
        nid = _nota(contas["emp"]["oid"])
        r = self._post(contas["emp"], nid, valor=150.5, tomador_nome="TEST_ Novo Tomador", confirmar=False)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["previa"] is True and d["motivo"]
        m = {x["campo"]: x for x in d["mudou"]}
        assert set(m) == {"valor", "tomador_nome"}
        assert m["valor"]["antes"] == 100.0 and m["valor"]["depois"] == 150.5
        assert seed.db.nfse_notas.find_one({"nf_id": nid}).get("substituida_por") is None


# Status ACBr e metadados
class TestAcbrStatus:
    def test_ac05_sem_emitente(self, contas):
        r = requests.get(f"{API}/office/acbr/status", headers=contas["outro"]["h"], timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["pronto"] is False and r.json()["bloqueio"]["codigo"] == "AC-05"

    def test_ac02_sem_certificado(self, contas):
        seed.db.nfse_emitentes.insert_one({"office_id": contas["outro"]["oid"], "cnpj": CNPJ, "nome": "TEST_ Emitente", "certificado_ok": False, "removido_em": None})
        r = requests.get(f"{API}/office/acbr/status", headers=contas["outro"]["h"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["bloqueio"]["codigo"] == "AC-02" and len(d["emitentes"]) == 1

    def test_nf11_sem_usos(self, contas):
        seed.db.nfse_emitentes.update_many({"office_id": contas["outro"]["oid"]}, {"$set": {"certificado_ok": True}})
        r = requests.get(f"{API}/office/acbr/status", headers=contas["outro"]["h"], timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["pronto"] is False and r.json()["bloqueio"]["codigo"] == "NF-11", r.text

    @pytest.mark.parametrize("ibge", ["123", "abcdefg", "35503080"])
    def test_metadados_ibge_invalido(self, contas, ibge):
        r = requests.get(f"{API}/office/acbr/metadados", params={"codigo_ibge": ibge}, headers=contas["emp"]["h"], timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "AC-08", r.text

    def test_metadados_cache(self, contas):
        seed.db.nfse_metadados.insert_one({"ibge": "9999990", "municipio": "TEST_ Cidade", "uf": "SP", "provedor": "Padrão Nacional", "provedor_emissao": "nacional",
                                           "credenciais": ["certificado"], "precisa_login": False, "ambientes": ["producao"], "em": dt.datetime.now(dt.timezone.utc)})
        r = requests.get(f"{API}/office/acbr/metadados", params={"codigo_ibge": "9999990"}, headers=contas["emp"]["h"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["provedor_emissao"] == "nacional" and d["municipio"] == "TEST_ Cidade" and "_id" not in d and "em" not in d


# Agenda do escritório
class TestAgenda:
    def test_fluxo_completo(self, contas):
        c, o = contas["emp"], contas["outro"]
        dia = (dt.date.today() + dt.timedelta(days=3)).isoformat()
        mes = dia[:7]
        r = requests.post(f"{API}/office/agenda", json={"titulo": "TEST_ Reunião", "data": dia, "hora": "10:30", "local": "Sala 1"}, headers=c["h"], timeout=30)
        assert r.status_code == 200, r.text
        ag = r.json()["ag_id"]
        # AG-02 mesmo horário e responsável
        r = requests.post(f"{API}/office/agenda", json={"titulo": "TEST_ Choque", "data": dia, "hora": "10:30"}, headers=c["h"], timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "AG-02", r.text
        # GET mês
        r = requests.get(f"{API}/office/agenda", params={"mes": mes}, headers=c["h"], timeout=30)
        assert r.status_code == 200, r.text
        it = [x for x in r.json()["itens"] if x["ag_id"] == ag]
        assert it and it[0]["titulo"] == "TEST_ Reunião" and it[0]["status"] == "marcado" and it[0]["hora"] == "10:30" and it[0]["responsavel_nome"]
        # isolamento: outro espaço não vê nem mexe
        r = requests.get(f"{API}/office/agenda", params={"mes": mes}, headers=o["h"], timeout=30)
        assert all(x["ag_id"] != ag for x in r.json()["itens"])
        assert requests.put(f"{API}/office/agenda/{ag}/status", json={"status": "feito"}, headers=o["h"], timeout=30).status_code == 404
        assert requests.delete(f"{API}/office/agenda/{ag}", headers=o["h"], timeout=30).status_code == 404
        # status feito / cancelado
        for st in ("feito", "cancelado"):
            r = requests.put(f"{API}/office/agenda/{ag}/status", json={"status": st}, headers=c["h"], timeout=30)
            assert r.status_code == 200, r.text
            r = requests.get(f"{API}/office/agenda", params={"mes": mes}, headers=c["h"], timeout=30)
            assert [x for x in r.json()["itens"] if x["ag_id"] == ag][0]["status"] == st
        # status inválido
        assert requests.put(f"{API}/office/agenda/{ag}/status", json={"status": "xx"}, headers=c["h"], timeout=30).status_code == 422
        # cancelado libera o horário
        r = requests.post(f"{API}/office/agenda", json={"titulo": "TEST_ Novo no horário", "data": dia, "hora": "10:30"}, headers=c["h"], timeout=30)
        assert r.status_code == 200, r.text
        ag2 = r.json()["ag_id"]
        # DELETE
        for a in (ag, ag2):
            assert requests.delete(f"{API}/office/agenda/{a}", headers=c["h"], timeout=30).status_code == 200
        r = requests.get(f"{API}/office/agenda", params={"mes": mes}, headers=c["h"], timeout=30)
        assert all(x["ag_id"] not in (ag, ag2) for x in r.json()["itens"])
        assert requests.delete(f"{API}/office/agenda/{ag}", headers=c["h"], timeout=30).status_code == 404

    def test_validacoes(self, contas):
        c = contas["emp"]
        dia = (dt.date.today() + dt.timedelta(days=4)).isoformat()
        assert requests.post(f"{API}/office/agenda", json={"titulo": "TEST_ x", "data": dia, "hora": "25:00"}, headers=c["h"], timeout=30).status_code == 422
        r = requests.post(f"{API}/office/agenda", json={"titulo": "TEST_ x", "data": dia, "hora": "09:00", "client_id": "cli_inexistente"}, headers=c["h"], timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "AG-01", r.text
        assert requests.get(f"{API}/office/agenda", headers={"Authorization": "Bearer x"}, timeout=30).status_code == 401
