# Iter267: rateio (split Asaas) em todas as cobranças, PATCH do rateio pela equipe, relatório do parceiro (/parceiro/resumo)
# e remunerações mês a mês do cliente direto (/simulacao/consumidor/remuneracoes).
# NÃO cria cobranças no Asaas. Limpa tudo o que cria (por code/user_id/pedido_id/payment_id) e restaura a simulação do teste@.
import asyncio
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone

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
PROMO = f"TESTRT{SUF}"
PROMO2 = f"TESTRU{SUF}"
WALLET = str(uuid.uuid4())
WALLET2 = str(uuid.uuid4())
P_EMAIL = f"test_parceiro_{SUF.lower()}@exemplo.com"
P_PASS = "TestParc123!"
CLI_IDS = [f"user_TEST{SUF}{i}" for i in range(3)]
PED = f"sp_TEST{SUF}"
STATE = {}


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
    uid = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    STATE["sim_backup"] = DB.simulacoes.find_one({"user_id": uid})
    yield
    DB.promo_codes.delete_many({"code": {"$in": [PROMO, PROMO2]}})
    DB.rateios.delete_many({"code": {"$in": [PROMO, PROMO2]}})
    DB.users.delete_many({"user_id": {"$in": CLI_IDS}})
    pu = DB.users.find_one({"email": P_EMAIL})
    if pu:
        DB.user_sessions.delete_many({"user_id": pu["user_id"]})
        DB.users.delete_one({"user_id": pu["user_id"]})
    DB.servico_pedidos.delete_many({"pedido_id": PED})
    bk = STATE.get("sim_backup")
    if bk:
        DB.simulacoes.replace_one({"_id": bk["_id"]}, bk)
    else:
        DB.simulacoes.delete_many({"user_id": uid})


# ---------------- (1) Code check: toda cobrança de usuário leva o rateio (ou o split do profissional)
class TestCodeCheck:
    def test_compila(self):
        r = subprocess.run([sys.executable, "-m", "py_compile", "/app/backend/server.py"], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def test_todas_cobrancas_com_split(self):
        lines = open("/app/backend/server.py").read().splitlines()
        sem = []
        for i, ln in enumerate(lines):
            if re.search(r'_asaas\("POST",\s*"/(payments|subscriptions)"', ln):
                win = "\n".join(lines[max(0, i - 8): i + 3])
                if "_rateio_split" not in win and "_pro_split" not in win:
                    sem.append(i + 1)
        assert not sem, f"cobranças sem split: linhas {sem}"


# ---------------- (2) Admin: criar com parceiro_email e editar rateio
class TestAdminPromo:
    def test_a_criar(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": PROMO, "pct": 10, "parceiro_nome": "TEST Parceiro", "parceiro_wallet": WALLET,
                                                              "rateio_pct": 15, "parceiro_email": P_EMAIL.upper()})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["parceiro_email"] == P_EMAIL and d["rateio_pct"] == 15 and d["parceiro_wallet"] == WALLET
        assert "_id" not in d
        g = adm.get(f"{BASE_URL}/api/admin/promo-codes").json()
        it = next(x for x in g if x["code"] == PROMO)
        assert it.get("parceiro_email") == P_EMAIL

    def test_b_patch_campos(self, adm):
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO.lower()}", json={"rateio_pct": 20, "parceiro_nome": " TEST Novo ", "parceiro_wallet": WALLET2,
                                                                                   "parceiro_email": f" {P_EMAIL.upper()} "})
        assert r.status_code == 200, r.text
        p = DB.promo_codes.find_one({"code": PROMO})
        assert p["rateio_pct"] == 20 and p["parceiro_nome"] == "TEST Novo" and p["parceiro_wallet"] == WALLET2 and p["parceiro_email"] == P_EMAIL

    def test_c_patch_zero(self, adm):
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"rateio_pct": 0})
        assert r.status_code == 200, r.text
        assert DB.promo_codes.find_one({"code": PROMO})["rateio_pct"] == 0

    def test_d_patch_invalido(self, adm):
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"rateio_pct": 50.5})
        assert r.status_code == 400 and "rateio_invalido" in r.text
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"rateio_pct": -1})
        assert r.status_code == 400 and "rateio_invalido" in r.text
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": PROMO2, "pct": 5, "rateio_pct": 60})
        assert r.status_code == 400 and "rateio_invalido" in r.text
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"parceiro_wallet": "xyz"})
        assert r.status_code == 400 and "carteira_invalida" in r.text
        r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/NAOEXISTE{SUF}", json={"rateio_pct": 5})
        assert r.status_code == 404
        assert DB.promo_codes.find_one({"code": PROMO})["rateio_pct"] == 0  # nada mudou

    def test_e_split_respeita_zero(self):
        import server
        DB.users.insert_one({"user_id": CLI_IDS[2], "email": f"test_cli2_{SUF.lower()}@exemplo.com", "name": "TEST Split", "promo_code": PROMO, "created_at": datetime.now(timezone.utc)})

        async def run():
            a = await server._rateio_split(CLI_IDS[2])  # rateio 0 -> sem split
            await server.db.promo_codes.update_one({"code": PROMO}, {"$set": {"rateio_pct": 12.5}})
            b = await server._rateio_split(CLI_IDS[2])
            return a, b
        a, b = asyncio.run(run())
        assert a == {}
        assert b == {"split": [{"walletId": WALLET2, "percentualValue": 12.5}]}

    def test_f_sem_admin(self, cli):
        r = cli.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"rateio_pct": 5})
        assert r.status_code in (401, 403)


# ---------------- (3) Relatório do parceiro
class TestParceiro:
    def test_a_comum(self, cli):
        r = cli.get(f"{BASE_URL}/api/parceiro/resumo")
        assert r.status_code == 200, r.text
        assert r.json() == {"parceiro": False, "codigos": []}

    def test_b_sem_login(self):
        assert requests.get(f"{BASE_URL}/api/parceiro/resumo", timeout=30).status_code == 401

    def test_c_dono(self):
        s = requests.Session()
        r = s.post(f"{BASE_URL}/api/auth/signup", json={"email": P_EMAIL, "password": P_PASS, "name": "TEST Parceiro Dono", "accept_terms": True})
        assert r.status_code == 200, r.text
        now = datetime.now(timezone.utc)
        # o relatório fica preso à conta: a equipe liga o e-mail depois que o dono se cadastra (PATCH fixa parceiro_user_id)
        adm = _login("equipe@inssfacil.com", "EquipeINSS2026")
        assert adm.patch(f"{BASE_URL}/api/admin/promo-codes/{PROMO}", json={"parceiro_email": P_EMAIL}).status_code == 200
        DB.users.insert_many([
            {"user_id": CLI_IDS[0], "email": f"test_cli0_{SUF.lower()}@exemplo.com", "name": "Joana Maria Silva", "promo_code": PROMO, "promo_em": now, "created_at": now},
            {"user_id": CLI_IDS[1], "email": f"test_cli1_{SUF.lower()}@exemplo.com", "name": "Pedro", "promo_code": PROMO, "promo_em": now - timedelta(days=3), "created_at": now - timedelta(days=3)}])
        DB.rateios.insert_many([
            {"payment_id": f"pay_TEST{SUF}a", "code": PROMO, "valor": 15.0, "cliente_ref": CLI_IDS[0], "em": now},
            {"payment_id": f"pay_TEST{SUF}b", "code": PROMO, "valor": 7.5, "cliente_ref": CLI_IDS[1], "em": now - timedelta(days=70)}])
        p = _login(P_EMAIL, P_PASS)
        r = p.get(f"{BASE_URL}/api/parceiro/resumo")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["parceiro"] is True and len(d["codigos"]) == 1
        c = d["codigos"][0]
        assert c["code"] == PROMO and c["rateio_pct"] == 12.5 and c["desconto_pct"] == 10 and c["ativo"] is True
        nomes = sorted(x["nome"] for x in c["clientes"])
        assert len(c["clientes"]) == 3  # 2 + o cliente do teste de split
        assert "Joana S." in nomes and "Pedro" in nomes and not any("Silva" in n or "Maria" in n for n in nomes)
        assert c["total_recebido"] == 22.5 and c["recebido_mes"] == 15.0 and c["pagamentos"] == 2
        assert [u["valor"] for u in c["ultimos"]] == [15.0, 7.5]
        assert "email" not in str(c["clientes"]).lower()


# ---------------- (4) Remunerações mês a mês na simulação do cliente direto
class TestRemuneracoes:
    def test_a_sem_servico(self):
        p = _login(P_EMAIL, P_PASS)  # conta TEST do parceiro (sem nenhum serviço/plano)
        r = p.post(f"{BASE_URL}/api/simulacao/consumidor/remuneracoes", json={"itens": [{"competencia": "01/2020", "valor": 1000}]})
        assert r.status_code == 402, r.text

    def test_b_incluir_corrigir_tirar(self, cli):
        DB.servico_pedidos.insert_one({"pedido_id": PED, "user_id": cli.uid, "slug": "simulacao-beneficio", "nome": "TEST Simulação", "centavos": 0, "forma": "teste",
                                       "status": "pago", "paid_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc), "teste_sem_cobranca": True})
        DB.simulacoes.update_one({"user_id": cli.uid}, {"$set": {"leitura.tempo.cnis": {"tc": 120, "tc_ec": 100}, "leitura.remuneracoes": []}}, upsert=True)  # já há leitura/vínculos
        u = f"{BASE_URL}/api/simulacao/consumidor/remuneracoes"
        r = cli.post(u, json={"itens": [{"competencia": "03/2020", "valor": 3000}, {"competencia": "01/2020", "valor": 2000}, {"competencia": "12/2019", "valor": 1500}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["competencias"] == 3 and [x["competencia"] for x in d["remuneracoes"]] == ["12/2019", "01/2020", "03/2020"]
        assert all(x["manual"] is True for x in d["remuneracoes"])
        assert isinstance(d["media_centavos"], int) and d["media_centavos"] > 0 and isinstance(d["media_80_centavos"], int)
        m1 = d["media_centavos"]
        r = cli.post(u, json={"itens": [{"competencia": "01/2020", "valor": 9000}, {"competencia": "12/2019", "valor": None}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["competencias"] == 2 and {x["competencia"]: x["valor"] for x in d["remuneracoes"]} == {"01/2020": 9000, "03/2020": 3000}
        assert d["media_centavos"] > m1
        s = DB.simulacoes.find_one({"user_id": cli.uid})
        assert len(s["leitura"]["remuneracoes"]) == 2 and s["leitura"]["tempo"]["media_centavos"] == d["media_centavos"]
        assert s["leitura"]["tempo"]["media_80_centavos"] == d["media_80_centavos"]
        STATE["media"] = d["media_centavos"]

    def test_c_invalidos(self, cli):
        u = f"{BASE_URL}/api/simulacao/consumidor/remuneracoes"
        for bad in ({"itens": [{"competencia": "13/2020", "valor": 1}]}, {"itens": [{"competencia": "2020-01", "valor": 1}]},
                    {"itens": [{"competencia": "01/2020", "valor": -5}]}, {"itens": []}):
            r = cli.post(u, json=bad)
            assert r.status_code == 422, (bad, r.status_code, r.text)

    def test_d_tirar_tudo(self, cli):
        u = f"{BASE_URL}/api/simulacao/consumidor/remuneracoes"
        r = cli.post(u, json={"itens": [{"competencia": "01/2020", "valor": None}, {"competencia": "03/2020", "valor": None}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["competencias"] == 0 and d["media_centavos"] is None


def test_sem_leitura_409(cli):
    DB.simulacoes.update_one({"user_id": cli.uid}, {"$unset": {"leitura.tempo": ""}})
    r = cli.post(f"{BASE_URL}/api/simulacao/consumidor/remuneracoes", json={"itens": [{"competencia": "01/2020", "valor": 1000}]})
    assert r.status_code in (402, 409), r.text


def test_relatorio_nao_vale_so_pelo_email():
    """Quem só troca o próprio e-mail para o do parceiro não vê o relatório (vale a conta fixada pela equipe)."""
    DB.promo_codes.update_one({"code": PROMO}, {"$set": {"parceiro_user_id": "outra_conta"}})
    p = _login(P_EMAIL, P_PASS)
    assert p.get(f"{BASE_URL}/api/parceiro/resumo").json()["parceiro"] is False
