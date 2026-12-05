"""Iteration 116: Entrar com PIN, acesso por código só e-mail, multa de cancelamento (30% do residual), estorno atômico, tempo conferido."""
import os
import sys
import uuid
import asyncio
import threading
from datetime import datetime, timezone, timedelta

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
C = {"users": [], "pedidos": [], "grants": [], "lines": [], "codigos_ck": []}
NOW = lambda: datetime.now(timezone.utc)


def signup(tag):
    email = f"test_it116_{tag}_{RUN}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST It116 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}, uid, email


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for p in C["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for g in C["grants"]:
        DB.credit_grants.delete_one({"grant_id": g})
        DB.invoice_lines.delete_many({"key": f"estorno:{g}"})
    for uid in C["users"]:
        for c in ("servico_pedidos", "estornos", "notifications", "conferencias_motor", "pin_reset_codes"):
            DB[c].delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def u1():
    return signup("pin")


def entrar(email, pin):
    return requests.post(f"{BASE}/auth/pin/entrar", json={"email": email, "pin": pin}, timeout=30)


# ---- PIN
class TestPin:
    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_definir_status_entrar(self, u1):
        h, uid, email = u1
        assert requests.get(f"{BASE}/auth/pin", headers=h, timeout=30).json() == {"tem_pin": False}
        assert requests.put(f"{BASE}/auth/pin", json={"pin": "12a4"}, headers=h, timeout=30).status_code == 422
        assert requests.put(f"{BASE}/auth/pin", json={"pin": "123"}, headers=h, timeout=30).status_code == 422
        r = requests.put(f"{BASE}/auth/pin", json={"pin": "246813"}, headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert requests.get(f"{BASE}/auth/pin", headers=h, timeout=30).json() == {"tem_pin": True}
        assert DB.users.find_one({"user_id": uid}, {"_id": 0, "pin_hash": 1})["pin_hash"] != "246813"  # só o hash
        r = entrar(email.upper(), "246813")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["session_token"] and d["user"]["user_id"] == uid and "pin_hash" not in d["user"]
        me = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {d['session_token']}"}, timeout=30)
        assert me.status_code == 200 and me.json()["user_id"] == uid

    def test_pin_put_sem_auth_401(self):
        assert requests.put(f"{BASE}/auth/pin", json={"pin": "1234"}, timeout=30).status_code == 401

    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_mesmo_401_para_todos(self, u1):
        h, uid, email = u1
        a = entrar(email, "999999")
        b = entrar(f"naoexiste_{RUN}@example.com", "1234")
        h2, uid2, email2 = signup("sempin")
        c = entrar(email2, "1234")
        assert a.status_code == b.status_code == c.status_code == 401
        assert a.json() == b.json() == c.json() == {"detail": "credenciais_invalidas"}
        DB.users.update_one({"user_id": uid}, {"$set": {"pin_falhas": 0, "pin_janela": None}})

    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_teste_account_0482(self):
        r = entrar("teste@inssfacil.com", "0482")
        assert r.status_code == 200, r.text
        assert r.json()["user"]["email"] == "teste@inssfacil.com"

    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_bloqueio_5_erros(self):
        h, uid, email = signup("bloq")
        assert requests.put(f"{BASE}/auth/pin", json={"pin": "1357"}, headers=h, timeout=30).status_code == 200
        for i in range(5):
            assert entrar(email, "0000").status_code == 401
        r = entrar(email, "1357")
        assert r.status_code == 401 and r.json() == {"detail": "credenciais_invalidas"}
        u = DB.users.find_one({"user_id": uid}, {"_id": 0, "pin_bloqueio": 1, "pin_falhas": 1})
        assert u.get("pin_bloqueio") is not None

    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_redefinir(self, u1):
        h, uid, email = u1
        assert requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"email": email}, timeout=30).json() == {"ok": True}
        assert requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"email": f"x_{RUN}@example.com"}, timeout=30).json() == {"ok": True}
        r = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"email": email, "codigo": "000000", "pin": "1111"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido"
        r = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"email": email, "codigo": "12", "pin": "1111"}, timeout=30)
        assert r.status_code in (400, 422)

    @pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
    def test_delete_pin(self, u1):
        h, uid, email = u1
        assert requests.delete(f"{BASE}/auth/pin", headers=h, timeout=30).json() == {"ok": True}
        assert requests.get(f"{BASE}/auth/pin", headers=h, timeout=30).json() == {"tem_pin": False}
        assert entrar(email, "246813").status_code == 401


# ---- Acesso por código: só e-mail
@pytest.mark.skip(reason="superado: PIN agora é CPF + PIN (/auth/pin/entrar exige cpf, conta nova já nasce com PIN, iter137) e /auth/codigo/* saiu; coberto por test_iter137_cpf_pin_conta")
class TestCodigoSoEmail:
    def test_celular_contato_invalido(self):
        for cel in ("11987654321", "+55 11 98765-4321"):
            r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": cel, "dispositivo": f"dev-{RUN}"}, timeout=30)
            assert r.status_code == 400, r.text
            assert "contato_invalido" in r.text

    def test_email_funciona(self):
        r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": f"test_it116_cod_{RUN}@example.com", "dispositivo": f"dev-{RUN}"}, timeout=30)
        assert r.status_code == 202 and r.json()["estado"] == "codigo_enviado", r.text


# ---- Multa de cancelamento (pura)
def test_valor_cancelamento_puro():
    import estorno
    v = estorno.valor("cancelamento", 64900, 30, 10)
    m = v["memoria"]
    assert (m["residual"], m["multa"], v["devolver"]) == (43267, 12980, 30287), v


# ---- Estorno via API (pedido de teste inserido para usuário de teste)
def pedido(uid, dias, periodicidade="mensal", centavos=64900):
    pid = f"TEST_ped_{uuid.uuid4().hex[:8]}"
    t = NOW() - timedelta(days=dias)
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "relatorio-caso", "nome": "TEST Plano", "centavos": centavos, "status": "pago",
                                   "forma": "PIX", "periodicidade": periodicidade, "modelo": "assinatura" if periodicidade else "avulso",
                                   "paid_at": t, "created_at": t, "isento": False})
    C["pedidos"].append(pid)
    return pid


class TestEstornoCancelamento:
    def test_cancelamento_regras(self):
        h, uid, _ = signup("est")
        r = requests.post(f"{BASE}/estornos", json={"pedido_id": pedido(uid, 3), "gatilho": "cancelamento"}, headers=h, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TE-04", r.text
        r = requests.post(f"{BASE}/estornos", json={"pedido_id": pedido(uid, 20, None), "gatilho": "cancelamento"}, headers=h, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "so_assinatura", r.text
        pid = pedido(uid, 10)
        r = requests.post(f"{BASE}/estornos", json={"pedido_id": pid, "gatilho": "cancelamento"}, headers=h, timeout=60)
        assert r.status_code == 200, r.text
        e = r.json()
        assert e["memoria"]["residual"] == 43267 and e["memoria"]["multa"] == 12980 and e["valor_devolver"] == 30287, e["memoria"]
        assert e["estado"] == "concluido", e["estado"]
        lst = requests.get(f"{BASE}/estornos", headers=h, timeout=30).json()
        mine = next(x for x in lst if x["pedido_id"] == pid)
        assert "Valor devolvido" in mine["acompanhamento"]["valor"], mine["acompanhamento"]

    def test_concorrencia_um_estorno(self):
        h, uid, _ = signup("conc")
        pid = pedido(uid, 1, None, 10000)
        res = []
        def go():
            res.append(requests.post(f"{BASE}/estornos", json={"pedido_id": pid, "gatilho": "arrependimento"}, headers=h, timeout=60).status_code)
        ts = [threading.Thread(target=go) for _ in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert DB.estornos.count_documents({"pedido_id": pid}) == 1, res
        assert sorted(res).count(200) == 1 and all(s in (200, 409) for s in res), res


# ---- cobranca.estornar com multa (mongo de teste, office de teste)
def test_cobranca_estornar_multa():
    from motor.motor_asyncio import AsyncIOMotorClient
    import cobranca
    office = f"TEST_off_{RUN}"

    async def run():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        out = {}
        for tag, dias, rest in (("late", 10, 6), ("ontime", 2, 10)):
            gid = f"TEST_gr_{tag}_{RUN}"
            C["grants"].append(gid)
            await db.credit_grants.insert_one({"grant_id": gid, "office_id": office, "tipo": "plano", "valor_pago": 100.0, "concedido": 10, "bonus": 0,
                                               "quantidade": rest, "ativo": True, "paid_at": NOW() - timedelta(days=dias)})
            out[tag] = await cobranca.estornar(db, office, "desistencia", gid)
        out["rep"] = await cobranca.estornar(db, office, "desistencia", f"TEST_gr_late_{RUN}")
        return out
    o = asyncio.run(run())
    assert o["late"]["residual"] == 60.0 and o["late"]["multa"] == 18.0 and o["late"]["valor"] == 42.0, o["late"]
    assert o["ontime"]["multa"] == 0.0 and o["ontime"]["valor"] == 100.0 and o["ontime"]["integral"] is True, o["ontime"]
    assert o["rep"]["repetido"] is True and o["rep"]["valor"] == 42.0


# ---- Tempo conferido
def test_tempo_conferido():
    import conferencia
    from test_motor_estorno_puro import entrada
    h, uid, _ = signup("tempo")
    r = requests.get(f"{BASE}/conferencia/tempo", headers=h, timeout=30)
    assert r.status_code == 200 and r.json() == {"tempo": None}
    saida = conferencia.executar(entrada(), "base-teste-1")
    DB.conferencias_motor.insert_one({"motor_id": f"TEST_m_{RUN}", "user_id": uid, "saida": saida, "created_at": NOW()})
    t = requests.get(f"{BASE}/conferencia/tempo", headers=h, timeout=30).json()["tempo"]
    cf1 = next(x for x in saida["resultados"] if x["regra"]["id"] == "CF-01")
    if cf1["estado"] != "comprovado":
        assert t is None
        pytest.skip(f"CF-01 not comprovado in fixture: {cf1['estado']}")
    assert isinstance(t["anos"], int) and isinstance(t["meses"], int) and isinstance(t["dias"], int)
    assert len(t["comparacao"]) in (1, 2) and all(c["situacao"] in ("atinge", "nao_atinge") for c in t["comparacao"])
    assert "%" not in str(t)
    assert requests.get(f"{BASE}/conferencia/tempo", timeout=30).status_code == 401
