# Iter268: convite do parceiro (admin envia link -> dono cria a conta/entra e vê o relatório) e
# remunerações no modo manual (vínculos preenchidos à mão, sem documento).
# Cria só dados TEST (códigos TESTCV*, contas TEST_ @exemplo.com) e apaga por code/user_id ao final.
import os
import random
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6].upper()
C1, C2, C3 = f"TESTCVA{SUF}", f"TESTCVB{SUF}", f"TESTCVC{SUF}"
E1 = f"test_cv1_{SUF.lower()}@exemplo.com"
E2 = f"test_cv2_{SUF.lower()}@exemplo.com"
E3 = f"test_cv3_{SUF.lower()}@exemplo.com"
EBAD = f"test_cvbad_{SUF.lower()}@exemplo.com"
WALLET = str(uuid.uuid4())
S = {"uids": [], "peds": []}


def _cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) == 1:
            continue
        for _ in range(2):
            s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
            d = (s * 10) % 11
            n.append(0 if d == 10 else d)
        c = "".join(map(str, n))
        if not DB.users.find_one({"cpf": c}):
            return c


def _conta(email=None):
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": _cpf(), "nome": f"TEST_Parceiro {SUF}", "pin": "482913",
                                                                    "email": email, "aceite": True}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"criar-conta falhou {r.status_code} {r.text[:200]}")
    d = r.json()
    S["uids"].append(d["user"]["user_id"])
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {d['session_token']}"
    s.uid = d["user"]["user_id"]
    return s


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login admin falhou")
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['session_token']}"
    return s


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    DB.promo_codes.delete_many({"code": {"$in": [C1, C2, C3]}})
    for uid in S["uids"]:
        DB.user_sessions.delete_many({"user_id": uid})
        DB.simulacoes.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": S["peds"]}})


def _err(r):
    d = r.json().get("detail")
    return d.get("codigo") if isinstance(d, dict) else d


class TestConviteParceiro:
    def test_01_criar_codigos(self, adm):
        for code, email in [(C1, E1), (C2, E2), (C3, None)]:
            r = adm.post(f"{BASE_URL}/api/admin/promo-codes", json={"code": code, "pct": 10, "rateio_pct": 10, "parceiro_wallet": WALLET,
                                                                     "parceiro_nome": "Joana Teste Silva", "parceiro_email": email})
            assert r.status_code == 200, r.text
            assert r.json()["parceiro_user_id"] is None

    def test_02_convite_sem_email_pa03(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C3}/convite")
        assert r.status_code == 400 and _err(r) == "PA-03"

    def test_03_convite_nao_admin_e_404(self, adm):
        s = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=30)
        if s.status_code == 200:
            r = requests.post(f"{BASE_URL}/api/admin/promo-codes/{C1}/convite", headers={"Authorization": f"Bearer {s.json()['session_token']}"})
            assert r.status_code in (401, 403)
        assert requests.post(f"{BASE_URL}/api/admin/promo-codes/{C1}/convite").status_code in (401, 403)
        assert adm.post(f"{BASE_URL}/api/admin/promo-codes/NAOEXISTE{SUF}/convite").status_code == 404

    def test_04_convite_link(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C1.lower()}/convite")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["email"] == E1 and isinstance(d["enviado"], bool)
        assert "/parceiro-convite/" in d["link"] and d["link"].startswith("http")
        tok = d["link"].rsplit("/", 1)[1]
        assert tok == DB.promo_codes.find_one({"code": C1})["convite_token"]
        S["t1"] = tok
        S["link1"] = d["link"]
        S["enviado"] = d["enviado"]

    def test_05_ver_convite_publico(self):
        r = requests.get(f"{BASE_URL}/api/parceiro/convite/{S['t1']}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["code"] == C1 and d["nome"] == "Joana" and d["rateio_pct"] == 10
        assert d["email"] == E1[:2] + "•••" + E1[E1.index("@"):]
        assert E1 not in r.text

    def test_06_token_invalido_pa01(self):
        r = requests.get(f"{BASE_URL}/api/parceiro/convite/tokeninvalido{SUF}")
        assert r.status_code == 404 and _err(r) == "PA-01"

    def test_07_lista_admin_sem_token(self, adm):
        r = adm.get(f"{BASE_URL}/api/admin/promo-codes")
        assert r.status_code == 200
        it = [x for x in r.json() if x["code"] == C1]
        assert it and "convite_token" not in it[0]
        assert S["t1"] not in r.text

    def test_08_aceitar_sem_login(self):
        assert requests.post(f"{BASE_URL}/api/parceiro/convite/{S['t1']}/aceitar").status_code == 401

    def test_09_aceitar_conta_errada_pa02(self):
        b = _conta(EBAD)
        r = b.post(f"{BASE_URL}/api/parceiro/convite/{S['t1']}/aceitar")
        assert r.status_code == 403 and _err(r) == "PA-02"
        assert DB.promo_codes.find_one({"code": C1}).get("parceiro_user_id") is None
        assert b.get(f"{BASE_URL}/api/parceiro/resumo").json()["parceiro"] is False

    def test_10_aceitar_conta_certa(self):
        a = _conta(E1)
        S["a"] = a
        r = a.post(f"{BASE_URL}/api/parceiro/convite/{S['t1']}/aceitar")
        assert r.status_code == 200 and r.json() == {"ok": True, "code": C1}
        p = DB.promo_codes.find_one({"code": C1})
        assert p["parceiro_user_id"] == a.uid and "convite_token" not in p
        rr = a.get(f"{BASE_URL}/api/parceiro/resumo").json()
        assert rr["parceiro"] is True and [c["code"] for c in rr["codigos"]] == [C1]

    def test_11_token_uso_unico(self):
        assert requests.get(f"{BASE_URL}/api/parceiro/convite/{S['t1']}").status_code == 404
        assert S["a"].post(f"{BASE_URL}/api/parceiro/convite/{S['t1']}/aceitar").status_code == 404

    def test_12_patch_mesmo_email_mantem_dono(self, adm):
        # conta do dono troca de e-mail depois: PATCH com o mesmo e-mail do código não pode soltar o vínculo
        DB.users.update_one({"user_id": S["a"].uid}, {"$set": {"email": f"x_{E1}"}})
        try:
            r = adm.patch(f"{BASE_URL}/api/admin/promo-codes/{C1}", json={"parceiro_email": E1.upper(), "rateio_pct": 12})
            assert r.status_code == 200
            assert DB.promo_codes.find_one({"code": C1})["parceiro_user_id"] == S["a"].uid
        finally:
            DB.users.update_one({"user_id": S["a"].uid}, {"$set": {"email": E1}})

    def test_13_patch_email_novo_invalida_token(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C2}/convite")
        assert r.status_code == 200
        t2 = r.json()["link"].rsplit("/", 1)[1]
        assert requests.get(f"{BASE_URL}/api/parceiro/convite/{t2}").status_code == 200
        assert adm.patch(f"{BASE_URL}/api/admin/promo-codes/{C2}", json={"parceiro_email": E3}).status_code == 200
        r = requests.get(f"{BASE_URL}/api/parceiro/convite/{t2}")
        assert r.status_code == 404 and _err(r) == "PA-01"

    def test_14_conta_sem_email_recebe_email_do_convite(self, adm):
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C2}/convite")
        assert r.status_code == 200 and r.json()["email"] == E3
        t3 = r.json()["link"].rsplit("/", 1)[1]
        c = _conta(None)
        S["c"] = c
        r = c.post(f"{BASE_URL}/api/parceiro/convite/{t3}/aceitar")
        assert r.status_code == 200, r.text
        assert DB.users.find_one({"user_id": c.uid})["email"] == E3
        assert DB.promo_codes.find_one({"code": C2})["parceiro_user_id"] == c.uid
        assert c.get(f"{BASE_URL}/api/parceiro/resumo").json()["parceiro"] is True

    def test_15_conta_sem_email_mas_email_ja_usado_pa02(self, adm):
        assert adm.patch(f"{BASE_URL}/api/admin/promo-codes/{C3}", json={"parceiro_email": EBAD}).status_code == 200
        DB.promo_codes.update_one({"code": C3}, {"$set": {"parceiro_user_id": None}})  # já ligado não recebe convite novo (PA-04)
        r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C3}/convite")
        t = r.json()["link"].rsplit("/", 1)[1]
        d = _conta(None)
        r = d.post(f"{BASE_URL}/api/parceiro/convite/{t}/aceitar")
        assert r.status_code == 403 and _err(r) == "PA-02"
        assert not DB.users.find_one({"user_id": d.uid}).get("email")


def test_ja_ligado_pa04(adm):
    DB.promo_codes.update_one({"code": C3}, {"$set": {"parceiro_user_id": "conta_x"}})
    r = adm.post(f"{BASE_URL}/api/admin/promo-codes/{C3}/convite")
    assert r.status_code == 409 and _err(r) == "PA-04"


class TestRemuneracoesManual:
    def test_16_manual_vinculos_depois_remuneracoes(self):
        c = S.get("c") or pytest.skip("sem conta")
        ped = f"sp_TEST{SUF}"
        S["peds"].append(ped)
        now = datetime.now(timezone.utc)
        DB.servico_pedidos.insert_one({"pedido_id": ped, "user_id": c.uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now,
                                       "created_at": now, "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
        u = f"{BASE_URL}/api/simulacao/consumidor/remuneracoes"
        r = c.post(u, json={"itens": [{"competencia": "01/2020", "valor": 2000}]})
        assert r.status_code == 409 and _err(r) == "SD-05"
        r = c.post(f"{BASE_URL}/api/simulacao/consumidor/tempo", json={"vinculos": [{"empregador": "TEST Empresa", "inicio": "2010-01-01", "fim": "2020-12-31"}]})
        assert r.status_code == 200, r.text
        assert r.json()["tc"] > 0
        s = DB.simulacoes.find_one({"user_id": c.uid})
        assert s["leitura"]["manual"] is True and s["leitura"]["remuneracoes"] == []
        r = c.post(u, json={"itens": [{"competencia": "01/2020", "valor": 2000}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["competencias"] == 1 and d["remuneracoes"][0]["manual"] is True
        assert isinstance(d["media_centavos"], int) and d["media_centavos"] >= 200000
        assert isinstance(d["media_80_centavos"], int)
        s = DB.simulacoes.find_one({"user_id": c.uid})
        assert s["leitura"]["tempo"]["media_centavos"] == d["media_centavos"]
        assert s["leitura"]["tempo"]["cnis"]["tc"] > 0  # tempo manual preservado
