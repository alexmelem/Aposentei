"""Iter287: reteste das correções da iter286 (travas TR-SV, etapas na rota de serviços, CRM no Volume, DJEN-04, suporte IA).
Requer: python ui_setup_iter286.py setup (tokens em /tmp/ui286.json)."""
import json
import os
import sys

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
CTX = json.load(open("/tmp/ui286.json"))
ETAPAS = ["1. Entender o caso", "2. Conferir a prova", "3. Calcular", "4. Pedir e recorrer", "5. Entregar", "6. Fechar o financeiro"]


def H(kind):
    return {"Authorization": f"Bearer {CTX[kind]['tok']}", "Content-Type": "application/json"}


def servicos(kind):
    r = requests.get(f"{API}/espaco/servicos", headers=H(kind), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Trava do recurso judicial no contábil
class TestTravaContabil:
    def test_lista_traz_travado(self):
        it = next((s for s in servicos("contabil")["servicos"] if s["slug"] == "peca-judicial-recurso"), None)
        assert it is not None, "peca-judicial-recurso ausente da lista do contábil"
        assert it["pode"] is False and it["travado"] is True and it["codigo"] == "TR-SV", it
        assert "ato privativo de advogado" in it["motivo"].lower(), it["motivo"]

    def test_detalhe_travado(self):
        r = requests.get(f"{API}/espaco/servico/peca-judicial-recurso", headers=H("contabil"))
        assert r.status_code == 200 and r.json()["pode"] is False and r.json()["codigo"] == "TR-SV", r.text

    def test_usar_403(self):
        r = requests.post(f"{API}/espaco/servico/peca-judicial-recurso/usar", json={"key": "TEST_iter287_k1"}, headers=H("contabil"))
        assert r.status_code == 403, r.text
        assert r.json()["detail"]["codigo"] == "TR-SV", r.text

    def test_escritorio_nao_travado(self):
        r = requests.get(f"{API}/espaco/servico/peca-judicial-recurso", headers=H("escritorio"))
        assert r.status_code == 200 and not r.json().get("travado"), r.text


# ---- Etapas na rota de serviços
@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_servicos_com_etapa(kind):
    d = servicos(kind)
    assert d["servicos"], kind
    sem = [s["slug"] for s in d["servicos"] if not isinstance(s.get("etapa"), int) or s.get("etapa_nome") not in ETAPAS]
    assert not sem, f"{kind}: itens sem etapa válida {sem}"
    assert [f"{e['numero']}. {e['nome']}" for e in d["etapas"]] == ETAPAS, d["etapas"]


# ---- CRM no plano Volume
def test_crm_volume():
    sys.path.insert(0, "/app/backend")
    import cobranca as cob
    for p in ("ilim_contador_volume", "ilim_empresa_volume"):
        assert p in cob.ILIMITADOS, p
    src = open("/app/backend/server.py").read()
    assert 'CRM_PLANOS_NIVEL = ("_inter", "_pro", "_volume")' in src


# ---- DJEN só no escritório
@pytest.mark.parametrize("kind", ["contabil", "empresa"])
def test_djen_outros_espacos_403(kind):
    r = requests.post(f"{API}/office/djen/oabs", json={"numero": "123456", "uf": "SP"}, headers=H(kind))
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "DJEN-04", r.text


def test_djen_escritorio_ok():
    h = H("escritorio")
    r = requests.post(f"{API}/office/djen/oabs", json={"numero": "112233", "uf": "MG"}, headers=h)
    assert r.status_code == 200 and r.json()["uf"] == "MG", r.text
    assert requests.delete(f"{API}/office/djen/oabs/112233/MG", headers=h).status_code == 200


# ---- Suporte IA
class TestSuporteIA:
    def test_uso_do_app_nao_escala(self):
        r = requests.post(f"{API}/suporte/ia", json={"pergunta": "onde vejo os prazos no app?"}, headers=H("escritorio"), timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        print("IA:", d)
        assert d["escalar"] is False and len(d["resposta"]) > 10

    def test_caso_escala(self):
        r = requests.post(f"{API}/suporte/ia", json={"pergunta": "qual o prazo do meu recurso?"}, headers=H("escritorio"), timeout=90)
        assert r.status_code == 200, r.text
        assert r.json()["escalar"] is True, r.text
