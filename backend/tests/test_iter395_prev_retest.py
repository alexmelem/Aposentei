# Iter395: reteste das correções da iter394 (PV-01 antes do 402, regra indicada volta a auto via PUT, pensão sem regra indicada, slugs únicos)
# Requer: python3 /app/backend/tests/ui_setup_iter336_apoio.py setup  (tokens em /tmp/iter336.json)
import json
import os
import re
import time

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def st():
    if not os.path.exists("/tmp/iter336.json"):
        pytest.skip("rode ui_setup_iter336_apoio.py setup")
    return json.load(open("/tmp/iter336.json"))


@pytest.fixture(scope="module")
def H(st):
    return {"Authorization": f"Bearer {st['owner']['token']}"}


@pytest.fixture(scope="module")
def sem_assinatura(st):
    from pymongo import MongoClient
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    db.subscriptions.delete_many({"office_id": st["owner"]["office_id"]})  # escritório TEST_ do setup
    return db


@pytest.fixture(scope="module")
def caso(H):
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_Cliente Ret395"}, timeout=30)
    assert cli.status_code == 200, cli.text
    cs = requests.post(f"{API}/office/cases", headers=H, json={"title": "TEST_Caso Ret395", "client_id": cli.json()["client_id"]}, timeout=30)
    assert cs.status_code == 200, cs.text
    return cs.json()["case_id"]


# Catálogo: slugs únicos por família
def test_catalogo_slugs_unicos():
    src = open("/app/frontend/src/catalogoPrevidenciario.ts").read()
    adm_block = src.split("BALOES_ADM")[1].split("BALOES_JUD")[0]
    jud_block = src.split("BALOES_JUD")[1]
    adm = [("rec" if ", REC)" in ln else "adm") + "-" + re.search(r'adm\("(\w+)"', ln).group(1) for ln in adm_block.splitlines() if re.search(r'adm\("', ln)]
    jud = ["jud-" + m for m in re.findall(r'jud\("(\w+)"', jud_block)]
    assert len(adm) == 15 and len(set(adm)) == 15, adm
    assert len(jud) == 15 and len(set(jud)) == 15, jud
    assert "rec-apos_tempo" in adm


# Prontidão vem antes do 402 (sem assinatura)
class TestPV01SemAssinatura:
    def test_pv01_sem_assinatura(self, H, caso, sem_assinatura):
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=H, json={"slug": "peca-administrativa-previdenciaria", "relato": "TEST_", "especie_chave": "apos_idade"}, timeout=60)
        print(r.status_code, r.text[:300])
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "PV-01"
        assert [f["item"] for f in r.json()["detail"]["faltas"]] == ["tempo", "media"]

    def test_pv02_sem_assinatura(self, H, caso, sem_assinatura):
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=H, json={"slug": "peca-judicial-previdenciaria", "relato": "TEST_", "especie_chave": "zzz"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PV-02"

    def test_sem_especie_cai_no_402(self, H, caso, sem_assinatura):
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=H, json={"slug": "peca-administrativa-previdenciaria", "relato": "TEST_"}, timeout=60)
        print(r.status_code, r.text[:200])
        assert r.status_code in (402, 403)

    def test_apoio_bloqueado_antes(self, st, caso, sem_assinatura):
        HA = {"Authorization": f"Bearer {st['apoio']['token']}"}
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=HA, json={"slug": "peca-administrativa-previdenciaria", "relato": "TEST_", "especie_chave": "apos_idade"}, timeout=60)
        assert r.status_code == 403

    def test_job_pv01(self, H, caso, sem_assinatura):
        # rota usada pelo app (PecaGuiada): o PV-01 tem de aparecer no estado do job
        r = requests.post(f"{API}/office/cases/{caso}/pecas/job", headers=H, json={"slug": "peca-administrativa-previdenciaria", "relato": "TEST_", "especie_chave": "apos_idade"}, timeout=60)
        print("job", r.status_code, r.text[:300])
        if r.status_code == 422:
            assert r.json()["detail"]["codigo"] == "PV-01"
            return
        assert r.status_code == 200
        jid = r.json()["job_id"]
        for _ in range(15):
            j = requests.get(f"{API}/pecas/job/{jid}", headers=H, timeout=30).json()
            if j.get("estado") != "gerando":
                break
            time.sleep(1)
        print("job estado", j)
        assert j.get("estado") == "erro" and j.get("status") == 422
        assert "PV-01" in json.dumps(j.get("detail"))


# Regra da média
class TestRegraMedia:
    itens = [{"sid": f"s{a}{m}", "competencia": f"{m:02d}/{a}", "valor": 3000.0 + (a - 1995) * 10, "empresa": "TEST_Loja"} for a in range(1995, 2019) for m in range(1, 13)]

    def _preparar(self, H, caso):
        per = {"modo": "periodos", "nascimento": "1958-03-10", "sexo": "F",
               "periodos": [{"pid": "p1", "empresa": "TEST_Loja", "inicio": "1985-01-01", "fim": "2019-10-31"}]}
        assert requests.put(f"{API}/casos/{caso}/periodos", headers=H, json=per, timeout=30).status_code == 200
        r = requests.put(f"{API}/casos/{caso}/salarios", headers=H, json={"itens": self.itens, "regra": "ec103"}, timeout=60)
        assert r.status_code == 200, r.text[:300]
        return requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()

    def test_put_indicada_volta_auto(self, H, caso):
        g = self._preparar(H, caso)
        ind = g["regra_indicada"]
        assert ind and g["regra_auto"] is True and g["regra"] == ind
        outra = next(x for x in ("ec103", "direito_adquirido", "pcd", "rural") if x != ind)
        r = requests.put(f"{API}/casos/{caso}/salarios", headers=H, json={"itens": self.itens, "regra": outra}, timeout=60)
        assert r.json()["regra_auto"] is False and r.json()["regra"] == outra
        r = requests.put(f"{API}/casos/{caso}/salarios", headers=H, json={"itens": self.itens, "regra": ind}, timeout=60)
        assert r.status_code == 200
        print("volta", r.json()["regra"], r.json()["regra_auto"])
        assert r.json()["regra_auto"] is True and r.json()["regra"] == ind
        g2 = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        assert g2["regra_auto"] is True and g2["regra"] == ind

    def test_pensao_sem_regra_indicada(self, H, caso):
        r = requests.put(f"{API}/casos/{caso}/periodos/pensao", headers=H, json={"ativo": True, "obito": "2020-05-10", "nome": "TEST_Falecido"}, timeout=30)
        assert r.status_code == 200, r.text[:300]
        try:
            g = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
            print("pensao", g["regra"], g["regra_indicada"], g["regra_auto"])
            assert g["regra_indicada"] is None
            ra = requests.post(f"{API}/casos/{caso}/salarios/regra-auto", headers=H, timeout=60).json()
            assert ra["regra_indicada"] is None
            p = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "pensao_morte"}, timeout=30).json()
            print("prontidao pensao", p)
            assert p["pronto"] is True
        finally:
            requests.put(f"{API}/casos/{caso}/periodos/pensao", headers=H, json={"ativo": False}, timeout=30)
        g3 = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        assert g3["regra_indicada"]  # desligou a pensão: volta a indicar
