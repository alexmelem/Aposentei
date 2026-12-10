"""Iter232: Temas 213/211/383/317 da TNU na análise do PPP (unit), semeadura na curadoria, aprovação persistente,
varrer com decisão aprovada e fundamentos das peças (pecas.ler/paragrafos e _peca_out).
Aprovação de TS-04: o estado original de base_aprovacoes é guardado e restaurado ao final (backend é reiniciado para recarregar)."""
import os
import subprocess
import sys
import time
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

import ppp_analise as pa  # noqa: E402
import base_curada as bc  # noqa: E402
import pecas as pc  # noqa: E402

HOJE = date(2026, 12, 10)


def _ppp(funcao, setor, desc, agentes, ini="01/01/2010", fim="31/12/2020"):
    return {"assinatura": {"representante": "Fulano"}, "responsaveis_registros": [{"nome": "Eng", "conselho": "CREA 123", "inicio": "01/01/2000"}],
            "periodos": [{"inicio": ini, "fim": fim, "funcao": funcao, "setor": setor, "gfip": "04", "descricao_atividades": desc, "agentes": agentes}]}


def _itens(r):
    return [x for p in r["periodos"] for x in p["itens"]]


def _ids(r):
    return {x["id"] for x in r["precedentes"]}


BIO = [{"agente": "Agentes biológicos (vírus e bactérias)", "intensidade": "", "tecnica": "Qualitativa", "epi_eficaz": "S", "ca": ["12345"]}]


# ---------- PPP análise (unit)
class TestPPPTemasTNU:
    def test_caso_a_tecnico_enfermagem_uti(self):
        r = pa.analisar(_ppp("Técnico de Enfermagem", "UTI", "Atende pacientes no hospital, realiza aspiração de vias aéreas e auxilia intubação orotraqueal.", BIO), {}, HOJE)
        it = _itens(r)
        assert any(x["tipo"] == "favoravel" and "não afasta o tempo especial" in x["texto"] and "profissional de saúde" in x["texto"] for x in it), it
        assert not any("o PPP declara EPI eficaz. Isso pode afastar" in x["texto"] for x in it), it
        assert {"TNU-213", "TNU-211", "TNU-383"} <= _ids(r)

    def test_caso_b_enfermeiro_enfermaria(self):
        r = pa.analisar(_ppp("Enfermeiro", "Enfermaria", "Atende pacientes internados no hospital, administra medicamentos e faz curativos.", BIO), {}, HOJE)
        it = _itens(r)
        assert any(x["tipo"] == "alerta" and "contestando o equipamento" in x["texto"] for x in it), it
        assert not any(x["tipo"] == "favoravel" and "profissional de saúde" in x["texto"] for x in it)
        assert "TNU-383" in _ids(r)

    def test_caso_c_dosimetria_sem_norma(self):
        ag = [{"agente": "Ruído", "intensidade": "92 dB(A)", "tecnica": "Dosimetria", "epi_eficaz": "S", "ca": []}]
        r = pa.analisar(_ppp("Operador", "Produção", "Opera máquina prensa durante toda a jornada de trabalho na linha.", ag), {}, HOJE)
        assert any(x["tipo"] == "alerta" and "dose ou dosimetria" in x["texto"] for x in _itens(r))
        assert "TNU-317" in _ids(r)

    def test_caso_d_nho01_sem_alerta(self):
        ag = [{"agente": "Ruído", "intensidade": "92 dB(A)", "tecnica": "NHO-01", "epi_eficaz": "S", "ca": []}]
        r = pa.analisar(_ppp("Operador", "Produção", "Opera máquina prensa durante toda a jornada de trabalho na linha.", ag), {}, HOJE)
        assert not any("NHO-01" in x["texto"] and x["tipo"] == "alerta" for x in _itens(r)), _itens(r)
        assert "TNU-317" not in _ids(r)

    def test_caso_e_utilizacao_nao_e_uti(self):
        r = pa.analisar(_ppp("Enfermeiro", "Ambulatório do hospital", "Atende pacientes com utilização de luvas e máscara, curativos e medicação.", BIO), {}, HOJE)
        it = _itens(r)
        assert pa._saude_critica(r and {"funcao": "Enfermeiro", "setor": "Ambulatório", "descricao_atividades": "utilização de luvas"}) is False
        assert any(x["tipo"] == "alerta" and "contestando o equipamento" in x["texto"] for x in it), it

    def test_limpeza_hospitalar_em_enfermaria(self):
        """Tema 383 não se aplica a limpeza: o setor 'Enfermaria' não deve fazer do faxineiro profissional de saúde."""
        p = {"funcao": "Auxiliar de limpeza", "setor": "Enfermaria", "descricao_atividades": "Limpeza de quartos no hospital"}
        assert pa._saude_hospital(p) is False


# ---------- varrer com decisão aprovada
class TestVarrer:
    def test_tema213_aprovado_nao_acusa(self):
        t = {"codigo": "TS-01", "status": "ENUNCIADA", "orgao": "TNU - Turma Nacional de Uniformização", "processo": "Tema 213 - PEDILEF 0004439-44.2010.4.03.6318/SP",
             "titulo": "Tema 213 da TNU: eficácia do EPI no PPP"}
        old = bc.DECISOES
        bc.DECISOES = [bc.decisao_ref(t)]
        try:
            assert bc.DECISOES[0]["numero"] == "213" and bc.DECISOES[0]["orgao"] == "TNU"
            a = bc.varrer("Conforme o Tema 213 da TNU (PEDILEF 0004439-44.2010.4.03.6318/SP), o EPI pode ser contestado.", [])
            assert not any(x["motivo"] == "citação de julgado" for x in a), a
            b = bc.varrer("Conforme o Tema 1090 do STJ, o EPI pode ser contestado.", [])
            assert any(x["motivo"] == "citação de julgado" for x in b), b
        finally:
            bc.DECISOES = old


# ---------- pecas.ler / paragrafos
class TestPecasFundamentos:
    TESES = [{"codigo": "TS-01", "titulo": "Tema 213 da TNU", "enunciado": "EPI pode ser contestado.", "orgao": "TNU", "processo": "Tema 213 - PEDILEF 0004439-44.2010.4.03.6318/SP",
              "ato": {"tipo": "Lei", "numero": "8.213/1991", "data": "1991-07-24"}, "apoio": []},
             {"codigo": "PAR-01", "titulo": "Recurso", "enunciado": "Tese do recurso.", "ato": {"tipo": "IN", "numero": "128/2022", "data": "2022-03-28"}, "apoio": []}]

    def _raw(self, origem_direito):
        import json
        secs = [{"titulo": t, "paragrafos": [{"texto": f"Texto {t}", "origem": origem_direito if pc._e_direito(t) else "fato:p1"}]}
                for t in pc.secoes_do_tipo("peca_judicial", self.TESES)]
        return json.dumps({"titulo": "Peça", "secoes": secs, "pendencias": []})

    def test_fundamentos_so_tese_citada(self):
        p = pc.ler(self._raw("tese:TS-01"), "peca_judicial", self.TESES)
        assert [f["titulo"] for f in p["fundamentos"]] == ["Tema 213 da TNU"], p["fundamentos"]
        f = p["fundamentos"][0]
        assert f["enunciado"] == "EPI pode ser contestado." and "Lei 8.213/1991" in f["norma"] and "Tema 213 da TNU" in f["decisao"]
        p["tipo"] = "peca_judicial"
        txt = "\n".join(pc.paragrafos(p))
        assert "TESES E NORMAS USADAS NESTE DOCUMENTO" in txt and "EPI pode ser contestado." in txt


# ---------- API: curadoria semeada + aprovação persistente + _peca_out
def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def adm():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


def _wait_backend():
    for _ in range(60):
        try:
            if requests.get(f"{BASE}/", timeout=5).status_code < 500:
                return
        except Exception:
            pass
        time.sleep(2)


class TestCuradoriaTemas:
    def test_semeados_sem_duplicar(self):
        n = list(DB.base_itens_novos.find({"tipo": "tese", "por": "Inclusão inicial (temas da TNU)"}, {"_id": 0, "codigo": 1, "item.processo": 1}))
        nums = sorted(x["item"]["processo"].split(" - ")[0] for x in n)
        assert nums == ["Tema 211", "Tema 213", "Tema 317", "Tema 383"], nums

    def test_base_curada_get(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada", headers=adm, timeout=30)
        assert r.status_code == 200 and "teses" in r.json()

    def test_propostas_ts_pendentes(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese", "so_pendentes": True}, headers=adm, timeout=60)
        assert r.status_code == 200
        it = {x["codigo"]: x for x in r.json()["itens"] if x["codigo"] in ("TS-01", "TS-02", "TS-03", "TS-04")}
        assert len(it) == 4, list(it)
        x = it["TS-03"]
        assert x["origem"]["orgao"].startswith("TNU") and "PEDILEF" in x["origem"]["processo"] and x["origem"]["data_decisao"] == "2026-09-24"
        assert "aerossol" in x["proposta"]["enunciado"] and x["proposta"]["requisitos"] and x["proposta"]["ato_fundamento"] == "AT-01"

    def test_aprovar_ts04_persiste_apos_reinicio(self, adm):
        orig = DB.base_aprovacoes.find_one({"tipo": "tese", "codigo": "TS-04"})
        t0 = time.time()
        try:
            r = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese", "codigo": "TS-04"}, headers=adm, timeout=60)
            campos = r.json()["itens"][0]["proposta"]
            body = {"acao": "aprovar", "campos": campos, "autorizacao": {"curador": "TEST_Curador", "parecer": "TEST_ aprovação de teste automatizado"}}
            a = requests.post(f"{BASE}/admin/base-curada/propostas/tese/TS-04", json=body, headers=adm, timeout=90)
            assert a.status_code == 200, a.text
            x = a.json()["itens"][0]
            assert x["estado"] == "aprovada" and x["pendente"] is False, x
            subprocess.run(["sudo", "supervisorctl", "restart", "backend"], capture_output=True, timeout=120)
            time.sleep(5); _wait_backend()
            h = _login("equipe@inssfacil.com", "EquipeINSS2026")
            g = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese", "codigo": "TS-04"}, headers=h, timeout=60)
            assert g.status_code == 200 and g.json()["itens"], g.text
            y = g.json()["itens"][0]
            assert y["estado"] == "aprovada" and y["pendente"] is False, y
            assert DB.base_itens_novos.count_documents({"tipo": "tese", "item.processo": {"$regex": "^Tema 317\\b"}}) == 1
        finally:
            if orig:
                DB.base_aprovacoes.replace_one({"_id": orig["_id"]}, orig)
            from datetime import datetime, timezone
            DB.base_curadoria_log.delete_many({"codigo": "TS-04", "autorizacao.curador": "TEST_Curador"})
            subprocess.run(["sudo", "supervisorctl", "restart", "backend"], capture_output=True, timeout=120)
            time.sleep(5); _wait_backend()


class TestPecaOut:
    def test_peca_out_fundamentos_sem_codigo(self):
        os.chdir("/app/backend")
        import importlib
        srv = importlib.import_module("server")
        p = {"office_id": None, "secoes": [], "pendencias": [], "pontos": [], "tipo": "peca_judicial",
             "fundamentos": [{"codigo": "TS-01", "titulo": "T", "enunciado": "E", "norma": "N", "decisao": "D"}]}
        out = srv._peca_out(p)
        assert out["fundamentos"] == [{"titulo": "T", "enunciado": "E", "norma": "N", "decisao": "D"}]
