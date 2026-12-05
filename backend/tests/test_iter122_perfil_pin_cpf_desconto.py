"""Iteração 122: escolha do primeiro acesso (perfil_inicial), PIN por CPF, desconto anual do consumidor, retestes da 121.
Cria contas TEST_ e apaga só pelos user_id criados."""
import asyncio
import hashlib
import os
import random
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
BASE = f"{_URL}/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
JWT_SECRET = os.environ["JWT_SECRET"]
CRIADOS: list = []


def gerar_cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) > 1:
            break
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = (s * 10) % 11
        n.append(0 if d == 10 else d)
    return "".join(map(str, n))


def fmt(c):
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"


def signup(tag):
    email = f"test_it122_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha122", "name": f"TEST_ It122 {tag}",
                                                   "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CRIADOS.append(d["user"]["user_id"])
    return {"Authorization": f"Bearer {d['session_token']}"}, d["user"]["user_id"], email


def plantar_pin_code(uid, codigo="654321"):
    t = datetime.now(timezone.utc)
    DB.pin_reset_codes.insert_one({"user_id": uid, "code_hash": hashlib.sha256(f"pinreset:{JWT_SECRET}:{codigo}".encode()).hexdigest(),
                                   "expires_at": t + timedelta(minutes=10), "used_at": None, "tentativas": 0, "created_at": t + timedelta(seconds=5)})


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for uid in CRIADOS:
        DB.pin_reset_codes.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---------------- Perfil inicial (primeiro acesso)
class TestPerfilInicial:
    @pytest.mark.skip(reason="superado: perfil não pode ser trocado depois de escolhido (PF-01, iter144) e toda conta nova já nasce com CPF + PIN (iter137)")
    def test_conta_nova_sem_perfil_e_escolha(self):
        h, uid, _ = signup("perfil")
        me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json()
        assert "perfil_inicial" in me and not me["perfil_inicial"]
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "advogado"}, headers=h, timeout=30)
        assert r.status_code == 422
        for p in ("contabil", "empresa", "consumidor", "escritorio"):
            r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": p}, headers=h, timeout=30)
            assert r.status_code == 200 and r.json()["perfil"] == p
        me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json()
        assert me["perfil_inicial"] == "escritorio"

    def test_sem_auth_401(self):
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, timeout=30)
        assert r.status_code == 401

    def test_contas_antigas_marcadas(self):
        for e in ("teste@inssfacil.com", "test_owner_desat@exemplo.com", "equipe@inssfacil.com"):
            u = DB.users.find_one({"email": e}, {"_id": 0, "perfil_inicial": 1})
            assert u and u.get("perfil_inicial"), e


# ---------------- PIN por CPF
class TestPinCpf:
    @pytest.mark.skip(reason="superado: perfil não pode ser trocado depois de escolhido (PF-01, iter144) e toda conta nova já nasce com CPF + PIN (iter137)")
    def test_pin_sem_cpf_409(self):
        h, _, _ = signup("semcpf")
        r = requests.put(f"{BASE}/auth/pin", json={"pin": "1357"}, headers=h, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "cpf_obrigatorio"

    def test_definir_e_entrar_com_cpf(self):
        h, uid, _ = signup("pin")
        cpf = gerar_cpf()
        DB.users.update_one({"user_id": uid}, {"$set": {"cpf": fmt(cpf)}})  # gravado com pontuação
        assert requests.put(f"{BASE}/auth/pin", json={"pin": "1357"}, headers=h, timeout=30).status_code == 200
        for c in (cpf, fmt(cpf)):
            r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": c, "pin": "1357"}, timeout=30)
            assert r.status_code == 200, r.text
            assert r.json()["user"]["user_id"] == uid and r.json()["session_token"]
            assert "pin_hash" not in r.json()["user"]
        errado = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "9999"}, timeout=30)
        inexist = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": gerar_cpf(), "pin": "1357"}, timeout=30)
        assert errado.status_code == 401 and inexist.status_code == 401
        assert errado.json()["detail"] == inexist.json()["detail"] == "credenciais_invalidas"

    @pytest.mark.skip(reason="superado: perfil não pode ser trocado depois de escolhido (PF-01, iter144) e toda conta nova já nasce com CPF + PIN (iter137)")
    def test_criar_pin_por_codigo_sem_pin_anterior(self):
        h, uid, _ = signup("reset")
        cpf = gerar_cpf()
        DB.users.update_one({"user_id": uid}, {"$set": {"cpf": cpf}})
        assert requests.get(f"{BASE}/auth/pin", headers=h, timeout=30).json()["tem_pin"] is False
        r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": fmt(cpf)}, timeout=30)
        assert r.status_code == 200 and r.json()["ok"] is True
        assert DB.pin_reset_codes.count_documents({"user_id": uid}) == 1
        assert requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": gerar_cpf()}, timeout=30).json() == {"ok": True}
        plantar_pin_code(uid)
        bad = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": "000000", "pin": "2468"}, timeout=30)
        assert bad.status_code == 400
        ok = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": "654321", "pin": "2468"}, timeout=30)
        assert ok.status_code == 200, ok.text
        reuse = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": "654321", "pin": "2468"}, timeout=30)
        assert reuse.status_code == 400
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": fmt(cpf), "pin": "2468"}, timeout=30)
        assert r.status_code == 200 and r.json()["user"]["user_id"] == uid


# ---------------- Catálogo do consumidor (15% de desconto no anual)
class TestDescontoConsumidor:
    def test_acompanhamento_anual_15(self):
        r = requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30)
        assert r.status_code == 200
        d = r.json()
        itens = d if isinstance(d, list) else (d.get("itens") or d.get("servicos") or d.get("catalogo") or [])
        it = next(x for x in itens if x.get("slug") == "acompanhamento-caso")
        assert it["preco_anual_centavos"] == 20298 and it["desconto_anual"] == 15


# ---------------- Retestes da 121
class TestRetestes121:
    def test_planos_texto_credito(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        import cobranca as cob
        e = cob.exibicao_plano("escritorio", "anual")
        assert e["creditos"] == 78 and e["casos_completos"] == 7 and "80 por cento" in e["credito_adicional_texto"]

    def test_prazo_indice_unico(self):
        idx = DB.prazos.index_information()
        assert any(v.get("unique") and v["key"] == [("user_id", 1), ("tipo", 1)] for v in idx.values())
