# Iter266: campanhas grátis, código promocional com rateio (split Asaas), revisão pelo melhor benefício (carta) e remunerações da ficha mista.
# NÃO cria cobranças no Asaas. Limpa tudo o que cria (por code/pedido_id/payment_id).
import asyncio
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6].upper()
CAMP = f"TESTCP{SUF}"
CAMP2 = f"TESTCQ{SUF}"
PROMO = f"TESTPR{SUF}"
WALLET = str(uuid.uuid4())


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou {r.status_code}")
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['session_token']}"
    return s


@pytest.fixture(scope="module")
def adm():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def cli():
    s = _login("teste@inssfacil.com", "teste123")
    s.uid = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    return s


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    uid = (DB.users.find_one({"email": "teste@inssfacil.com"}) or {}).get("user_id")
    DB.campanhas.delete_many({"code": {"$in": [CAMP, CAMP2]}})
    DB.campanha_usos.delete_many({"code": {"$in": [CAMP, CAMP2]}})
    DB.servico_pedidos.delete_many({"campanha": {"$in": [CAMP, CAMP2]}})
    DB.promo_codes.delete_many({"code": {"$in": [PROMO, f"TESTPX{SUF}"]}})
    DB.rateios.delete_many({"payment_id": f"pay_TEST{SUF}"})
    if uid:
        DB.users.update_one({"user_id": uid, "promo_code": PROMO}, {"$unset": {"promo_code": "", "promo_em": ""}})


# ---------------- Campanhas (admin)
class TestCampanhasAdmin:
    def test_a_slug_e_criar(self, adm):
        r = adm.get(f"{BASE_URL}/api/admin/campanhas")
        assert r.status_code == 200
        slugs = [s["slug"] for s in r.json()["servicos"]]
        assert "pagamento-nao-recebido" in slugs, slugs
        fim = (date.today() + timedelta(days=10)).isoformat()
        r = adm.post(f"{BASE_URL}/api/admin/campanhas", json={"code": CAMP.lower(), "nome": "TEST campanha", "slug": "pagamento-nao-recebido", "fim": fim, "dias_acesso": 30, "vagas": 1})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["code"] == CAMP and d["usados"] == 0 and d["active"] is True and "_id" not in d
        g = adm.get(f"{BASE_URL}/api/admin/campanhas").json()["campanhas"]
        it = next(c for c in g if c["code"] == CAMP)
        assert it["servico_nome"] and it["vagas"] == 1

    def test_b_erros(self, adm):
        u = f"{BASE_URL}/api/admin/campanhas"
        fim = (date.today() + timedelta(days=10)).isoformat()
        casos = [({"code": "AB", "slug": "pagamento-nao-recebido", "fim": fim, "dias_acesso": 5}, "codigo_invalido"),
                 ({"code": CAMP2}, "campos_obrigatorios"),
                 ({"code": CAMP2, "slug": "pagamento-nao-recebido", "fim": "2026-13-40", "dias_acesso": 5}, "data_invalida"),
                 ({"code": CAMP2, "slug": "pagamento-nao-recebido", "inicio": fim, "fim": "2020-01-01", "dias_acesso": 5}, "data_invalida"),
                 ({"code": CAMP2, "slug": "nao-existe", "fim": fim, "dias_acesso": 5}, "servico_invalido"),
                 ({"code": CAMP, "slug": "pagamento-nao-recebido", "fim": fim, "dias_acesso": 5}, "codigo_ja_existe")]
        for body, err in casos:
            r = adm.post(u, json=body)
            assert r.status_code in (400, 409) and err in r.text, (body, r.status_code, r.text[:200])

    def test_c_colisao_com_promo(self, adm):
        # promo com mesmo código de campanha -> 409; campanha com código de promo -> 409
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": CAMP, "pct": 10})
        assert r.status_code == 409 and "codigo_ja_existe" in r.text
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": f"TESTPX{SUF}", "pct": 5})
        assert r.status_code == 200, r.text
        fim = (date.today() + timedelta(days=10)).isoformat()
        r = adm.post(f"{BASE_URL}/api/admin/campanhas", json={"code": f"TESTPX{SUF}", "slug": "pagamento-nao-recebido", "fim": fim, "dias_acesso": 5})
        assert r.status_code == 409 and "codigo_ja_existe" in r.text

    def test_d_patch(self, adm):
        r = adm.patch(f"{BASE_URL}/api/admin/campanhas/{CAMP}", json={"nome": "TEST campanha 2"})
        assert r.status_code == 200
        assert DB.campanhas.find_one({"code": CAMP})["nome"] == "TEST campanha 2"
        assert adm.patch(f"{BASE_URL}/api/admin/campanhas/NAOEXISTE{SUF}", json={"nome": "x"}).status_code == 404
        assert adm.patch(f"{BASE_URL}/api/admin/campanhas/{CAMP}", json={"slug": "xx"}).status_code == 400


# ---------------- Campanha pública + resgate + vencimento
class TestCampanhaCliente:
    def test_a_publico(self):
        r = requests.get(f"{BASE_URL}/api/campanhas/{CAMP.lower()}", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["code"] == CAMP and d["slug"] == "pagamento-nao-recebido" and d["dias_acesso"] == 30 and d["vagas_restantes"] == 1
        assert requests.get(f"{BASE_URL}/api/campanhas/NADA{SUF}", timeout=30).status_code == 404

    def test_b_fora_da_data_ou_inativa(self, adm):
        amanha = (date.today() + timedelta(days=2)).isoformat()
        DB.campanhas.update_one({"code": CAMP}, {"$set": {"inicio": amanha}})
        r = requests.get(f"{BASE_URL}/api/campanhas/{CAMP}", timeout=30)
        DB.campanhas.update_one({"code": CAMP}, {"$set": {"inicio": date.today().isoformat()}})
        assert r.status_code == 404 and "CP-01" in r.text
        adm.patch(f"{BASE_URL}/api/admin/campanhas/{CAMP}", json={"active": False})
        r = requests.get(f"{BASE_URL}/api/campanhas/{CAMP}", timeout=30)
        adm.patch(f"{BASE_URL}/api/admin/campanhas/{CAMP}", json={"active": True})
        assert r.status_code == 404 and "CP-01" in r.text

    def test_c_resgatar(self, cli):
        r = cli.post(f"{BASE_URL}/api/campanhas/{CAMP}/resgatar")
        assert r.status_code == 200, r.text
        assert r.json()["slug"] == "pagamento-nao-recebido"
        p = DB.servico_pedidos.find_one({"campanha": CAMP, "user_id": cli.uid})
        assert p and p["status"] == "pago" and p["forma"] == "campanha" and p["centavos"] == 0 and p["campanha_ate"]
        assert DB.campanhas.find_one({"code": CAMP})["usados"] == 1
        pg = cli.get(f"{BASE_URL}/api/servicos/pagamento-nao-recebido/pagina").json()
        assert pg["liberado"] is True

    def test_d_segunda_vez_409_e_vagas_410(self, cli):
        # vagas=1 e usados=1 -> 410 (validação antes); com vagas maiores, mesmo CPF -> 409
        r = cli.post(f"{BASE_URL}/api/campanhas/{CAMP}/resgatar")
        assert r.status_code == 410 and "CP-02" in r.text, r.text
        assert requests.get(f"{BASE_URL}/api/campanhas/{CAMP}", timeout=30).status_code == 410
        DB.campanhas.update_one({"code": CAMP}, {"$set": {"vagas": 100}})
        r = cli.post(f"{BASE_URL}/api/campanhas/{CAMP}/resgatar")
        assert r.status_code == 409 and "CP-04" in r.text, r.text
        assert DB.servico_pedidos.count_documents({"campanha": CAMP}) == 1

    def test_e_pedidos_sem_desistir(self, cli):
        r = cli.get(f"{BASE_URL}/api/servicos/pedidos")
        assert r.status_code == 200
        rows = r.json() if isinstance(r.json(), list) else r.json().get("pedidos", [])
        p = next(x for x in rows if x.get("campanha") == CAMP)
        assert p["pode_desistir"] is False and p["pode_cancelar"] is False

    def test_f_vencida_bloqueia(self, cli):
        DB.servico_pedidos.update_one({"campanha": CAMP, "user_id": cli.uid}, {"$set": {"campanha_ate": datetime.now(timezone.utc) - timedelta(days=1)}})
        pg = cli.get(f"{BASE_URL}/api/servicos/pagamento-nao-recebido/pagina").json()
        assert pg["liberado"] is False
        r = cli.post(f"{BASE_URL}/api/pagamentos/consumidor/analisar")
        assert r.status_code == 402, (r.status_code, r.text[:200])


# ---------------- Código promocional com rateio
class TestPromoRateio:
    def test_a_erros(self, adm):
        u = f"{BASE_URL}/api/admin/promo-codes"
        r = adm.post(u, json={"code": PROMO, "pct": 10, "rateio_pct": 60, "parceiro_wallet": WALLET})
        assert r.status_code == 400 and "rateio_invalido" in r.text
        r = adm.post(u, json={"code": PROMO, "pct": 10, "rateio_pct": 10, "parceiro_wallet": "carteira ruim!"})
        assert r.status_code == 400 and "carteira_invalida" in r.text

    def test_b_criar(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": PROMO, "pct": 10, "parceiro_nome": "TEST Parceiro", "parceiro_wallet": WALLET, "rateio_pct": 15})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["parceiro_wallet"] == WALLET and d["rateio_pct"] == 15 and d["parceiro_nome"] == "TEST Parceiro"

    def test_c_vincular(self, cli):
        assert cli.post(f"{BASE_URL}/api/promo/vincular", json={"code": f"NADA{SUF}"}).status_code == 404
        u = DB.users.find_one({"user_id": cli.uid}, {"promo_code": 1})
        if u.get("promo_code"):
            pytest.skip("usuário de teste já tem promo_code")
        r = cli.post(f"{BASE_URL}/api/promo/vincular", json={"code": PROMO.lower()})
        assert r.status_code == 200 and r.json()["code"] == PROMO, r.text
        r = cli.post(f"{BASE_URL}/api/promo/vincular", json={"code": PROMO})
        assert r.status_code == 409 and "PC-02" in r.text

    def test_d_split_e_registrar(self, cli, adm):
        import server
        pay = {"id": f"pay_TEST{SUF}", "value": 100.0, "netValue": 100.0, "externalReference": "servico:TEST", "split": [{"walletId": WALLET, "percentualValue": 15}]}

        async def run():
            a = await server._rateio_split(cli.uid)
            await server.db.promo_codes.update_one({"code": PROMO}, {"$set": {"active": False}})
            b = await server._rateio_split(cli.uid)
            await server.db.promo_codes.update_one({"code": PROMO}, {"$set": {"active": True}})
            await server._rateio_registrar(pay)
            await server._rateio_registrar(pay)
            return a, b
        a, b = asyncio.run(run())
        assert a == {"split": [{"walletId": WALLET, "percentualValue": 15.0}]}
        assert b == {}
        rs = list(DB.rateios.find({"payment_id": pay["id"]}))
        assert len(rs) == 1 and rs[0]["valor"] == 15.0 and rs[0]["code"] == PROMO
        g = adm.get(f"{BASE_URL}/api/admin/promo-codes").json()
        it = next(x for x in g if x["code"] == PROMO)
        assert it["clientes"] == 1 and it["rateado"] == 15.0


# ---------------- Carta: revisão pelo melhor benefício
class TestCartaRevisao:
    BASE = {"especie": "tempo_transicao", "dib": "01/06/2022", "salario_beneficio": 5000, "rmi": 3000, "tempo_anos": 36, "sexo": "masculino"}

    def test_positivo(self):
        import motores as m
        r = m.carta(dict(self.BASE, nascimento="10/04/1958", media_atual=5000, media_80=5600, tempo_especial_anos=10), date(2026, 12, 15))
        assert r["achados"][0]["texto"].startswith("POSITIVO PARA A REVISÃO")
        assert any(x["rotulo"] == "Melhor regra na DIB" for x in r["resumo"]) and r.get("regras_analise")
        assert any("enquadramento especial" in x["texto"] for x in r["achados"])

    def test_nao_indicada(self):
        import motores as m
        r = m.carta(dict(self.BASE, rmi=9000, nascimento="10/04/1958", media_atual=5000), date(2026, 12, 15))
        assert r["achados"][0]["texto"].startswith("Revisão não indicada")

    def test_sem_nascimento(self):
        import motores as m
        r = m.carta(dict(self.BASE), date(2026, 12, 15))
        assert not any(x["rotulo"] == "Melhor regra na DIB" for x in r["resumo"]) and "regras_analise" not in r
        assert r["achados"][0]["texto"].startswith("A carta traz")


# ---------------- Ficha mista: remunerações mês a mês
from test_iter264_cnis_texto_ficha_mista import ofc, SINT  # noqa: E402,F401
import cnis_texto as ct  # noqa: E402


def _rems(vs, vid):
    v = next(x for x in vs if x["id"] == vid)
    return {x["competencia"]: x for x in v["remuneracoes"]}


class TestFichaRemuneracoes:
    def test_a_setup(self, ofc):
        ofc["db"].office_client_cnis.update_one({"client_id": ofc["cid"], "office_id": ofc["oid"]},
                                                {"$set": {"client_id": ofc["cid"], "office_id": ofc["oid"], "doc_id": ofc["did"], "leitura": ct.ler(SINT), "regularizados": [], "lido_em": ofc["agora"]}}, upsert=True)

    def test_b_corrigir_incluir_tirar(self, ofc):
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos/0/remuneracoes"
        r = ofc["s"].put(u, json={"itens": [{"competencia": "03/2010", "valor": 1650}, {"competencia": "05/2010", "valor": 1800}, {"competencia": "02/2010", "valor": None}]})
        assert r.status_code == 200, r.text[:300]
        m = _rems(r.json()["cnis"]["vinculos"], 0)
        assert m["03/2010"]["valor"] == 1650 and "AJUSTE-MANUAL" in m["03/2010"]["indicadores"]
        assert m["05/2010"]["valor"] == 1800 and "AJUSTE-MANUAL" in m["05/2010"]["indicadores"]
        assert m["02/2010"]["valor"] is None
        assert m["04/2010"]["valor"] == 1700 and "AJUSTE-MANUAL" not in m["04/2010"]["indicadores"]

    def test_c_invalida(self, ofc):
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos/0/remuneracoes"
        assert ofc["s"].put(u, json={"itens": [{"competencia": "13/2010", "valor": 1}]}).status_code == 422
        assert ofc["s"].put(f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos/99/remuneracoes", json={"itens": [{"competencia": "01/2010", "valor": 1}]}).status_code == 404

    def test_d_manual_mantem_rems(self, ofc):
        base = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos"
        orig = [{"id": i, "empregador": "", "inicio": ini, "fim": fim} for i, (ini, fim) in enumerate([("01/02/2010", "15/03/2011"), ("01/05/2012", ""), ("01/01/2015", "31/03/2015")])]
        r = ofc["s"].put(base, json={"vinculos": orig + [{"id": None, "empregador": "TEST_M1", "inicio": "01/01/2018", "fim": "31/12/2018"},
                                                          {"id": None, "empregador": "TEST_M2", "inicio": "01/01/2020", "fim": "31/12/2020"}]})
        assert r.status_code == 200, r.text[:300]
        man = {v["empregador"]: v["id"] for v in r.json()["cnis"]["vinculos"] if v["origem"] == "manual"}
        assert man == {"TEST_M1": 3, "TEST_M2": 4}, man
        # remuneração em vínculo incluído à mão; rem do vínculo 0 continua (feito no teste b)
        r = ofc["s"].put(f"{base}/4/remuneracoes", json={"itens": [{"competencia": "06/2020", "valor": 3333}]})
        assert r.status_code == 200
        assert _rems(r.json()["cnis"]["vinculos"], 4)["06/2020"]["valor"] == 3333
        # tira o manual do meio (M1) e tira o vínculo 1 da leitura
        body = [dict(orig[0]), dict(orig[1], removido=True), dict(orig[2]),
                {"id": 3, "manual": True, "empregador": "TEST_M1", "inicio": "01/01/2018", "fim": "31/12/2018", "removido": True},
                {"id": 4, "manual": True, "empregador": "TEST_M2", "inicio": "01/01/2020", "fim": "31/12/2020"}]
        r = ofc["s"].put(base, json={"vinculos": body})
        assert r.status_code == 200, r.text[:300]
        vs = r.json()["cnis"]["vinculos"]
        man = [v for v in vs if v["origem"] == "manual"]
        assert len(man) == 1 and man[0]["empregador"] == "TEST_M2" and man[0]["id"] == 3
        assert _rems(vs, 3)["06/2020"]["valor"] == 3333, "remuneração ajustada não acompanhou o vínculo manual"
        assert _rems(vs, 0)["03/2010"]["valor"] == 1650
        assert 1 not in {v["id"] for v in vs}
        # salva de novo só com os visíveis: tirado continua tirado, rems continuam
        body2 = [dict(orig[0]), dict(orig[2]), {"id": 3, "manual": True, "empregador": "TEST_M2", "inicio": "01/01/2020", "fim": "31/12/2020"}]
        vs = ofc["s"].put(base, json={"vinculos": body2}).json()["cnis"]["vinculos"]
        assert 1 not in {v["id"] for v in vs} and len([v for v in vs if v["origem"] == "manual"]) == 1
        assert _rems(vs, 3)["06/2020"]["valor"] == 3333 and _rems(vs, 0)["03/2010"]["valor"] == 1650

    def test_e_limpar(self, ofc):
        r = ofc["s"].put(f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos", json={"vinculos": []})
        assert r.status_code == 200
        vs = r.json()["cnis"]["vinculos"]
        assert len(vs) == 3 and all(v["origem"] == "cnis" for v in vs)
        m = _rems(vs, 0)
        assert m["03/2010"]["valor"] == 1600 and m["02/2010"]["valor"] == 1500
