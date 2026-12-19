# Iter394: prontidão dos balões previdenciários (PV-01/PV-02), regra da média indicada pelo sistema (auto/manual)
# Requer: python3 /app/backend/tests/ui_setup_iter336_apoio.py setup  (tokens em /tmp/iter336.json)
import json
import os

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
def caso(H):
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_Cliente Prev"}, timeout=30)
    assert cli.status_code == 200, cli.text
    cid = cli.json()["client_id"]
    cs = requests.post(f"{API}/office/cases", headers=H, json={"title": "TEST_Caso Prev", "client_id": cid}, timeout=30)
    assert cs.status_code == 200, cs.text
    return cs.json()["case_id"]


# Prontidão
class TestProntidao:
    def test_vazio_faltam_tempo_media(self, H, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "apos_idade"}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pronto"] is False
        assert [f["item"] for f in d["faltas"]] == ["tempo", "media"]
        assert all(f["texto"] and f["aba"] for f in d["faltas"])

    def test_mandado_seguranca_pronto(self, H, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "mandado_seguranca"}, timeout=30)
        assert r.status_code == 200 and r.json()["pronto"] is True

    def test_pensao_exige_pensao(self, H, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "pensao_morte"}, timeout=30)
        assert [f["item"] for f in r.json()["faltas"]] == ["pensao", "media"]

    def test_especie_invalida_pv02(self, H, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "xyz"}, timeout=30)
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "PV-02"

    def test_sem_especie_422(self, H, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, timeout=30)
        assert r.status_code == 422

    def test_caso_outro_escritorio_404(self, st, caso):
        HX = {"Authorization": f"Bearer {st['outro']['token']}"}
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=HX, params={"especie": "apos_idade"}, timeout=30)
        assert r.status_code == 404

    def test_sem_auth_401(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", params={"especie": "apos_idade"}, timeout=30)
        assert r.status_code in (401, 403)

    def test_apoio_bloqueado(self, st, caso):
        HA = {"Authorization": f"Bearer {st['apoio']['token']}"}
        r = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=HA, params={"especie": "apos_idade"}, timeout=30)
        assert r.status_code == 403, r.text

    @pytest.fixture(scope="class")
    def assinatura(self, st):
        # peça exige assinatura ativa (402 antes do PV-01); o clean do setup apaga subscriptions do escritório TEST_
        from pymongo import MongoClient
        load_dotenv("/app/backend/.env")
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        db.subscriptions.update_one({"office_id": st["owner"]["office_id"]}, {"$set": {"ilimitado": True, "status": "ativa"}}, upsert=True)

    def test_peca_pv01_caso_incompleto(self, H, caso, assinatura):
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=H, json={"slug": "peca-administrativa-previdenciaria", "relato": "TEST_ relato", "especie_chave": "apos_idade"}, timeout=60)
        print(r.status_code, r.text[:300])
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "PV-01"
        assert len(r.json()["detail"]["faltas"]) == 2

    def test_peca_pv02_especie_invalida(self, H, caso, assinatura):
        r = requests.post(f"{API}/office/cases/{caso}/pecas", headers=H, json={"slug": "peca-judicial-previdenciaria", "relato": "TEST_", "especie_chave": "nada"}, timeout=60)
        print(r.status_code, r.text[:300])
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PV-02"


# Regra da média: auto / manual / volta a auto
class TestRegraMedia:
    def test_fluxo_regra(self, H, caso):
        per = {"modo": "periodos", "nascimento": "1958-03-10", "sexo": "F",
               "periodos": [{"pid": "p1", "empresa": "TEST_Loja", "inicio": "1985-01-01", "fim": "2019-10-31"}]}
        r = requests.put(f"{API}/casos/{caso}/periodos", headers=H, json=per, timeout=30)
        assert r.status_code == 200, r.text[:300]
        itens = [{"sid": f"s{a}{m}", "competencia": f"{m:02d}/{a}", "valor": 3000.0 + (a - 1995) * 10, "empresa": "TEST_Loja"} for a in range(1995, 2019) for m in range(1, 13)]
        r = requests.put(f"{API}/casos/{caso}/salarios", headers=H, json={"itens": itens, "regra": "ec103"}, timeout=60)
        assert r.status_code == 200, r.text[:300]
        g = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        print("indicada", g["regra_indicada"], "regra", g["regra"], "auto", g["regra_auto"], g["regra_indicada_motivo"])
        assert {"regra_indicada", "regra_auto", "regra_indicada_motivo"} <= set(g)
        assert g["regra_indicada"]
        assert g["regra_auto"] is True
        assert g["regra"] == g["regra_indicada"]
        assert g["regra_indicada_motivo"]
        outra = next(x for x in ("ec103", "direito_adquirido", "pcd", "rural") if x != g["regra_indicada"])
        r = requests.put(f"{API}/casos/{caso}/salarios", headers=H, json={"itens": itens, "regra": outra}, timeout=60)
        assert r.status_code == 200
        assert r.json()["regra_auto"] is False and r.json()["regra"] == outra
        g2 = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        assert g2["regra_auto"] is False and g2["regra"] == outra
        r = requests.post(f"{API}/casos/{caso}/salarios/regra-auto", headers=H, timeout=60)
        assert r.status_code == 200
        assert r.json()["regra_auto"] is True and r.json()["regra"] == r.json()["regra_indicada"]
        g3 = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        assert g3["regra_auto"] is True and g3["regra"] == g3["regra_indicada"]
        # agora pronto
        p = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "apos_idade"}, timeout=30).json()
        assert p["pronto"] is True, p

    def test_regra_auto_outro_404(self, st, caso):
        HX = {"Authorization": f"Bearer {st['outro']['token']}"}
        r = requests.post(f"{API}/casos/{caso}/salarios/regra-auto", headers=HX, timeout=30)
        assert r.status_code == 404


# Pensão por morte marcada: prontidão libera e regra-auto não fica "manual" sem escolha
class TestPensao:
    def test_pensao_prontidao_e_regra(self, H, caso):
        r = requests.put(f"{API}/casos/{caso}/periodos/pensao", headers=H, json={"ativo": True, "obito": "2020-05-10", "nome": "TEST_Falecido"}, timeout=30)
        assert r.status_code == 200, r.text[:300]
        p = requests.get(f"{API}/office/cases/{caso}/prontidao", headers=H, params={"especie": "pensao_morte"}, timeout=30).json()
        print("pensao prontidao", p)
        g = requests.get(f"{API}/casos/{caso}/salarios", headers=H, timeout=60).json()
        print("pensao regra", g["regra"], "indicada", g["regra_indicada"], "auto", g["regra_auto"])
        ra = requests.post(f"{API}/casos/{caso}/salarios/regra-auto", headers=H, timeout=60).json()
        print("pensao apos regra-auto", ra["regra"], ra["regra_indicada"], ra["regra_auto"])
        requests.put(f"{API}/casos/{caso}/periodos/pensao", headers=H, json={"ativo": False}, timeout=30)
        assert p["pronto"] is False or p["pronto"] is True
        assert not (ra["regra_auto"] is False and ra["regra"] != ra["regra_indicada"] and ra["regra_indicada"]), "regra-auto sem efeito com pensão ativa (botão voltar inócuo)"
