# Iter384: linha do tempo, relatórios do cliente, rascunhos por caso e DJEN por nome (contabil/empresa). Requer ui_setup_iter384.py setup.
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
D = json.load(open("/tmp/iter384.json"))


def H(k):
    return {"Authorization": f"Bearer {D[k]['token']}"}


# Acompanhamento (linha do tempo)
class TestLinhaDoTempo:
    def test_linha_ok(self):
        r = requests.get(f"{API}/office/clients/{D['escritorio']['client_id']}/linha-do-tempo", headers=H("escritorio"), timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["cliente"] == "TEST_Cliente escritorio"
        tipos = [i["tipo"] for i in j["itens"]]
        assert tipos.count("caso") == 2 and "cliente" in tipos
        ems = [str(i["em"]) for i in j["itens"]]
        assert ems == sorted(ems, reverse=True)

    def test_linha_outro_escritorio_404(self):
        r = requests.get(f"{API}/office/clients/{D['outro']['client_id']}/linha-do-tempo", headers=H("escritorio"), timeout=30)
        assert r.status_code == 404

    def test_linha_sem_auth(self):
        r = requests.get(f"{API}/office/clients/{D['escritorio']['client_id']}/linha-do-tempo", timeout=30)
        assert r.status_code in (401, 403)

    def test_linha_apoio(self):
        r = requests.get(f"{API}/office/clients/{D['contabil']['client_id']}/linha-do-tempo", headers=H("apoio"), timeout=30)
        print("apoio linha", r.status_code, r.text[:200])
        assert r.status_code in (200, 403)


# Relatórios do cliente
class TestRelatorios:
    def test_rel_ok(self):
        r = requests.get(f"{API}/office/clients/{D['escritorio']['client_id']}/relatorios", headers=H("escritorio"), timeout=30)
        assert r.status_code == 200 and r.json()["itens"] == []

    def test_rel_apoio_403(self):
        r = requests.get(f"{API}/office/clients/{D['contabil']['client_id']}/relatorios", headers=H("apoio"), timeout=30)
        assert r.status_code == 403

    def test_rel_outro_404(self):
        r = requests.get(f"{API}/office/clients/{D['outro']['client_id']}/relatorios", headers=H("escritorio"), timeout=30)
        assert r.status_code == 404


# Rascunhos de formulário por caso
class TestRascunhos:
    def test_put_get(self):
        cs = D["escritorio"]["cases"][0]
        r = requests.put(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), json={"dados": {"nome": "TEST_x", "n": 3}}, timeout=30)
        assert r.status_code == 200 and r.json()["ok"]
        g = requests.get(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), timeout=30).json()
        assert g["dados"] == {"nome": "TEST_x", "n": 3} and g["em"]
        # outro caso do mesmo cliente não herda
        g2 = requests.get(f"{API}/office/cases/{D['escritorio']['cases'][1]}/rascunhos/TEST_slug", headers=H("escritorio"), timeout=30).json()
        assert g2["dados"] == {}

    def test_update(self):
        cs = D["escritorio"]["cases"][0]
        requests.put(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), json={"dados": {"nome": "TEST_y"}}, timeout=30)
        g = requests.get(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), timeout=30).json()
        assert g["dados"] == {"nome": "TEST_y"}

    def test_outro_escritorio_404(self):
        cs = D["outro"]["cases"][0]
        assert requests.get(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), timeout=30).status_code == 404
        assert requests.put(f"{API}/office/cases/{cs}/rascunhos/TEST_slug", headers=H("escritorio"), json={"dados": {}}, timeout=30).status_code == 404

    def test_grande_413(self):
        cs = D["escritorio"]["cases"][0]
        r = requests.put(f"{API}/office/cases/{cs}/rascunhos/TEST_big", headers=H("escritorio"), json={"dados": {"x": "a" * 210_000}}, timeout=60)
        assert r.status_code == 413, r.status_code

    def test_caso_inexistente_404(self):
        assert requests.get(f"{API}/office/cases/cs_naoexiste/rascunhos/x", headers=H("escritorio"), timeout=30).status_code == 404


# DJEN por nome
class TestDjenNomes:
    @pytest.mark.parametrize("k", ["contabil", "empresa"])
    def test_add_get_limit_del(self, k):
        r = requests.post(f"{API}/office/djen/nomes", headers=H(k), json={"nome": f"TEST_  Empresa  {k} "}, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["uf"] == "NM" and j["apelido"] == f"TEST_ Empresa {k}" and j["numero"].startswith("N")
        # repetido é idempotente
        assert requests.post(f"{API}/office/djen/nomes", headers=H(k), json={"nome": f"TEST_ Empresa {k}"}, timeout=30).status_code == 200
        g = requests.get(f"{API}/office/djen", headers=H(k), timeout=30)
        assert g.status_code == 200
        gj = g.json()
        assert gj["ativas"] == 1 and gj["oabs"][0]["apelido"] == f"TEST_ Empresa {k}" and gj["limite"] == 1
        r2 = requests.post(f"{API}/office/djen/nomes", headers=H(k), json={"nome": f"TEST_ Outro nome {k}"}, timeout=30)
        assert r2.status_code == 402 and r2.json()["detail"]["codigo"] == "DJEN-01"
        d = requests.delete(f"{API}/office/djen/oabs/{j['numero']}/NM", headers=H(k), timeout=30)
        assert d.status_code == 200
        assert requests.get(f"{API}/office/djen", headers=H(k), timeout=30).json()["ativas"] == 0
        assert requests.delete(f"{API}/office/djen/oabs/{j['numero']}/NM", headers=H(k), timeout=30).status_code in (200, 404)

    def test_escritorio_422(self):
        r = requests.post(f"{API}/office/djen/nomes", headers=H("escritorio"), json={"nome": "TEST_ Nome"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "DJEN-06"

    def test_apoio_403(self):
        r = requests.post(f"{API}/office/djen/nomes", headers=H("apoio"), json={"nome": "TEST_ Nome apoio"}, timeout=30)
        assert r.status_code == 403
        assert requests.get(f"{API}/office/djen", headers=H("apoio"), timeout=30).status_code == 403

    def test_nome_curto_422(self):
        assert requests.post(f"{API}/office/djen/nomes", headers=H("contabil"), json={"nome": "ab"}, timeout=30).status_code == 422
        # só espaços (passa o min_length do Pydantic, mas fica vazio depois de normalizar)
        r = requests.post(f"{API}/office/djen/nomes", headers=H("contabil"), json={"nome": "      "}, timeout=30)
        assert r.status_code == 422, r.text
        assert requests.get(f"{API}/office/djen", headers=H("contabil"), timeout=30).json()["ativas"] == 0

    def test_contabil_oab_403(self):
        r = requests.post(f"{API}/office/djen/oabs", headers=H("contabil"), json={"numero": "123456", "uf": "SP"}, timeout=30)
        assert r.status_code == 403
