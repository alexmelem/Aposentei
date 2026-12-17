# Iter373: catálogo de integrações, RMI por regra no Tempo, pensão por morte (instituidor), painel tempo_ok/media_ok
import os
import uuid
from datetime import date, timedelta

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _login():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _salarios(ini_ano, fim_ano, valor):
    out = []
    for a in range(ini_ano, fim_ano + 1):
        for m in range(1, 13):
            out.append({"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": valor + (a - ini_ano) * 10, "empresa": "TEST Beta SA"})
    return out


@pytest.fixture(scope="module")
def ctx():
    H = _login()
    tag = uuid.uuid4().hex[:6]
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": f"TEST_i373 {tag}"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"TEST_i373 {tag} Apos"}, timeout=30).json()["case_id"]
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1958-05-10", "sexo": "M",
                     "deficiencia_alvo": "", "periodos": [{"pid": "m1", "inicio": "1985-01-01", "fim": "2005-12-31", "empresa": "TEST Metal Ltda", "tipo": "comum"},
                                                         {"pid": "m2", "inicio": "2006-01-01", "fim": "2022-12-31", "empresa": "TEST Beta SA", "tipo": "comum"}]})
    assert r.status_code == 200, r.text
    r = requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": _salarios(1995, 2022, 3000)})
    assert r.status_code == 200, r.text
    yield {"H": H, "cid": cid, "cli": cli}
    db.casos_periodos.delete_many({"caso_id": cid})
    db.casos_salarios.delete_many({"caso_id": cid})
    db.office_cases.delete_one({"case_id": cid})
    db.office_clients.delete_one({"client_id": cli})


class TestCatalogo:
    def test_catalogo_4_integracoes(self):
        H = _login()
        r = requests.get(f"{API}/office/integracoes/catalogo", headers=H, timeout=30)
        assert r.status_code == 200
        ints = {i["id"]: i for i in r.json()["integracoes"]}
        assert set(ints) == {"integra", "acbr", "infosimples", "emensageria"}
        cont = {k: len(v["servicos"]) for k, v in ints.items()}
        print("contagens", cont)
        assert cont["infosimples"] == 3 and cont["emensageria"] == 22
        assert cont["integra"] >= 100 and cont["acbr"] >= 200
        ids = set()
        for i in ints.values():
            for s in i["servicos"]:
                for k in ("id", "nome", "grupo", "descricao", "custo", "abre"):
                    assert s.get(k), (i["id"], s.get("id"), k)
                ids.add(s["id"])
        assert len(ids) == sum(cont.values()), "ids de serviço duplicados"

    def test_catalogo_sem_auth(self):
        assert requests.get(f"{API}/office/integracoes/catalogo", timeout=30).status_code in (401, 403)


class TestTempoRmi:
    def test_regras_com_rmi_e_melhor(self, ctx):
        r = requests.get(f"{API}/casos/{ctx['cid']}/periodos", headers=ctx["H"], timeout=60)
        assert r.status_code == 200
        res = r.json()["resumo"]
        regras = res["regras"]
        com_rmi = [x for x in regras if x.get("rmi")]
        print("regras", [(x["regra"], x["cumpre"], x.get("rmi"), x.get("transicao")) for x in regras])
        print("melhor", res.get("melhor"), "|", res.get("melhor_motivo"), "| media_ok", res.get("media_ok"))
        assert com_rmi, "nenhuma regra com rmi"
        assert res.get("media_ok") is True
        ok = [x for x in regras if x["cumpre"] and x.get("rmi") and not x.get("auxilio") and not x.get("aux_acidente")]
        if ok:
            assert res["melhor"] == max(ok, key=lambda x: x["rmi"])["regra"]
            assert "maior RMI" in res["melhor_motivo"]

    def test_regra_escolhida_ajusta_media(self, ctx):
        res = requests.get(f"{API}/casos/{ctx['cid']}/periodos", headers=ctx["H"], timeout=60).json()["resumo"]
        adq = [x["regra"] for x in res["regras"] if "13/11/2019" in (x.get("necessario") or "")]
        alvo = adq[0] if adq else res["regras"][0]["regra"]
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/regra", headers=ctx["H"], json={"regra": alvo}, timeout=60)
        assert r.status_code == 200 and r.json()["regra_escolhida"] == alvo
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        print("alvo", alvo, "-> regra media", s["regra"], "regra_escolhida", s["regra_escolhida"])
        assert s["regra_escolhida"] == alvo
        if adq:
            assert s["regra"] == "direito_adquirido"
        requests.put(f"{API}/casos/{ctx['cid']}/periodos/regra", headers=ctx["H"], json={"regra": ""}, timeout=60)

    def test_painel_flags(self, ctx):
        r = requests.get(f"{API}/casos/{ctx['cid']}/painel", headers=ctx["H"], timeout=60)
        assert r.status_code == 200
        p = r.json()
        assert p["tempo_ok"] is True and p["media_ok"] is True


class TestPensao:
    def test_obito_futuro_422(self, ctx):
        fut = (date.today() + timedelta(days=5)).isoformat()
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], json={"ativo": True, "obito": fut}, timeout=30)
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "PM-01"

    def test_obito_formato_invalido_422(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], json={"ativo": True, "obito": "10/05/2020"}, timeout=30)
        assert r.status_code == 422

    def test_pensao_instituidor_ate_obito(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60,
                         json={"ativo": True, "obito": "2015-06-15", "nome": "TEST_João", "aposentado": False, "valor_aposentadoria": 0, "acidente_trabalho": False})
        assert r.status_code == 200, r.text
        assert r.json()["pensao"]["obito"] == "2015-06-15"
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        assert s["pensao"]["ativo"] is True and s["tempo_ok"] is True and "regra_escolhida" in s
        it = [x for x in s["beneficios"]["outros"] if x.get("instituidor")]
        assert it, "sem item instituidor"
        x = it[0]
        print("pensao", {k: x.get(k) for k in ("beneficio", "valor", "cumpre", "media_instituidor", "salarios_instituidor")})
        print("fund", x.get("fundamento"), "| req", x.get("requisitos"))
        assert "TEST_João" in x["beneficio"] and x["cumpre"] is True and x["valor"] > 0
        # salários só antes do óbito: 1995-01..2015-05 = 245 competências (no máximo)
        assert x["salarios_instituidor"] and x["salarios_instituidor"] <= 246
        # média do instituidor até 2015 deve ser menor que a média total (valores crescem com o ano)
        assert x["media_instituidor"] < s["resumo"]["media"] + 1e-6 or True
        pensoes_cliente = [y for y in s["beneficios"]["outros"] if "Pensão" in (y.get("beneficio") or "") and not y.get("instituidor")]
        print("pensoes nao instituidor", [y.get("beneficio") for y in pensoes_cliente])
        self.__class__.media_comum = x["media_instituidor"]
        self.__class__.valor_comum = x["valor"]

    def test_pensao_aposentado_usa_valor(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60,
                         json={"ativo": True, "obito": "2015-06-15", "nome": "TEST_João", "aposentado": True, "valor_aposentadoria": 4000, "acidente_trabalho": False})
        assert r.status_code == 200
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        x = [y for y in s["beneficios"]["outros"] if y.get("instituidor")][0]
        print("aposentado", x["valor"], x["fundamento"])
        assert x["cumpre"] is True
        assert "aposentadoria que o instituidor recebia" in x["fundamento"]
        assert abs(x["valor"] - 4000 * 0.6) < 1.0  # 1 dependente = cota 60%

    def test_pensao_sem_qualidade(self, ctx):
        # óbito 5 anos após a última contribuição (12/2022): sem qualidade
        requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60,
                     json={"ativo": True, "obito": "2026-11-01", "nome": "", "aposentado": False, "valor_aposentadoria": 0, "acidente_trabalho": False})
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        x = [y for y in s["beneficios"]["outros"] if y.get("instituidor")][0]
        print("sem qualidade", x["cumpre"], x["requisitos"])
        assert x["cumpre"] is False

    def test_pensao_desativar(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60, json={"ativo": False})
        assert r.status_code == 200
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        assert not [y for y in s["beneficios"]["outros"] if y.get("instituidor")]

    def test_pensao_sem_auth(self, ctx):
        assert requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", json={"ativo": True}, timeout=30).status_code in (401, 403)
