# Iter337: Painel do escritório GET /api/office/painel-clientes (melhor regra, data prevista, o que falta, apoio sem regra/valor, isolamento)
# Requer: python ui_setup_iter336_apoio.py setup (estado em /tmp/iter336.json)
import json
import os

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
HO = {"Authorization": f"Bearer {S['owner']['token']}"}
HA = {"Authorization": f"Bearer {S['apoio']['token']}"}
HX = {"Authorization": f"Bearer {S['outro']['token']}"}
PER = {"modo": "periodos", "nascimento": "1966-03-10", "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}
ST = {}


def painel(h):
    r = requests.get(f"{API}/office/painel-clientes", headers=h, timeout=120)
    assert r.status_code == 200, r.text
    return r.json()


def cli(d, cid):
    return next(c for c in d["clientes"] if c["client_id"] == cid)


class TestPainel:
    # setup: cliente A com caso preenchido, cliente B com caso vazio, cliente C sem caso
    def test_01_setup(self):
        for k, nome in (("a", "TEST_Painel Ana"), ("b", "TEST_Painel Bruno"), ("c", "TEST_Painel Carla")):
            r = requests.post(f"{API}/office/clients", headers=HO, json={"name": nome, "contact": "delivered@resend.dev"}, timeout=30)
            assert r.status_code == 200, r.text
            ST[k] = r.json()["client_id"]
        for k in ("a", "b"):
            r = requests.post(f"{API}/office/cases", headers=HO, json={"title": f"TEST_Caso {k}", "client_id": ST[k]}, timeout=30)
            assert r.status_code == 200, r.text
            ST["case_" + k] = r.json()["case_id"]
        p = requests.put(f"{API}/casos/{ST['case_a']}/periodos", headers=HO, json=PER, timeout=60)
        assert p.status_code == 200, p.text
        t = requests.post(f"{API}/casos/{ST['case_a']}/servicos/planejamento-previdenciario/avancar", headers=HO, json={"rascunho_pronto": True}, timeout=30)
        print("avancar", t.status_code, t.text[:200])

    def test_02_sem_auth(self):
        assert requests.get(f"{API}/office/painel-clientes", timeout=30).status_code in (401, 403)

    def test_03_estrutura(self):
        d = painel(HO)
        assert d["apoio"] is False and isinstance(d["clientes"], list)
        a = cli(d, ST["a"])
        for k in ("client_id", "nome", "contato", "casos", "documentos_faltando", "pendencias"):
            assert k in a
        assert a["nome"] == "TEST_Painel Ana" and a["contato"] == "delivered@resend.dev"
        assert isinstance(a["pendencias"], int)

    def test_04_caso_preenchido_melhor_regra(self):
        a = cli(painel(HO), ST["a"])
        cs = a["casos"][0]
        print(json.dumps(cs, ensure_ascii=False))
        assert cs["case_id"] == ST["case_a"] and cs["titulo"] == "TEST_Caso a"
        m = cs["melhor"]
        assert m and m["regra"] and m["data"], cs
        assert m["escolhida"] is False
        assert not any("Tempo de contribuição" in f for f in cs["falta"])

    def test_05_servico_em_andamento(self):
        cs = cli(painel(HO), ST["a"])["casos"][0]
        sv = [s for s in cs["servicos"] if s["codigo"] == "planejamento-previdenciario"]
        assert sv and sv[0]["etapa"] in ("Início", "Meio", "Fim"), cs["servicos"]

    def test_06_caso_vazio_falta(self):
        b = cli(painel(HO), ST["b"])
        cs = b["casos"][0]
        assert cs["melhor"] is None
        assert any(f.startswith("Informar ") and f.endswith(" em Tempo de contribuição") and "data de nascimento" in f for f in cs["falta"]), cs["falta"]

    def test_07_cliente_sem_caso_pendencia(self):
        c = cli(painel(HO), ST["c"])
        assert c["casos"] == []
        assert c["pendencias"] == len(c["documentos_faltando"]) + 1, c

    def test_08_pendencias_soma(self):
        for c in painel(HO)["clientes"]:
            if c["client_id"] in (ST["a"], ST["b"]):
                exp = len(c["documentos_faltando"]) + sum(len(x["falta"]) + len(x["servicos"]) for x in c["casos"])
                assert c["pendencias"] == exp

    def test_09_apoio_sem_regra_valor(self):
        d = painel(HA)
        assert d["apoio"] is True
        m = cli(d, ST["a"])["casos"][0]["melhor"]
        assert m and m["regra"] is None and m["valor"] is None and m["cenario"] is None and m["data"], m

    def test_10_isolamento(self):
        d = painel(HX)
        ids = {c["client_id"] for c in d["clientes"]}
        assert ST["a"] not in ids and ST["b"] not in ids and ST["c"] not in ids
        assert S["outro"]["client_id"] in ids
        own = {c["client_id"] for c in painel(HO)["clientes"]}
        assert S["outro"]["client_id"] not in own

    def test_11_alvo_escolhido(self):
        # alvo salvo no planejamento -> escolhida True
        db.casos_planejamento.update_one({"chave": f"o:{S['owner']['office_id']}", "caso_id": ST["case_a"]},
                                         {"$set": {"alvo": {"cenario": "c1", "cenario_nome": "TEST_Cen", "regra": "TEST_Regra X", "data": "2030-01-01", "valor": 3000.5}}}, upsert=True)
        cs = cli(painel(HO), ST["a"])["casos"][0]
        assert cs["melhor"]["escolhida"] is True and cs["melhor"]["regra"] == "TEST_Regra X" and cs["melhor"]["cenario"] == "TEST_Cen"
        ma = cli(painel(HA), ST["a"])["casos"][0]["melhor"]
        assert ma["regra"] is None and ma["valor"] is None and ma["escolhida"] is True
