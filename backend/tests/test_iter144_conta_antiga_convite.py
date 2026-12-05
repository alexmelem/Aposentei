# Iter144: perfil-inicial 200/409 PF-01, conta antiga sem CPF liga CPF pelo código do e-mail, convite -> membro
import hashlib, uuid
from datetime import datetime, timezone, timedelta
import pytest
import requests
from test_iter143_limpeza_jobs import BASE, DB, _cpf, _env

JWT_SECRET = _env("/app/backend/.env", "JWT_SECRET")
CRI = {"users": [], "offices": [], "members": []}


def _hash(c):
    return hashlib.sha256(f"pinreset:{JWT_SECRET}:{c}".encode()).hexdigest()


def _criar(email=None, nome="TEST_Iter144 Usuario"):
    DB.contas_cpf_ip.delete_many({})  # limite por IP (só dados de limite de taxa)
    cpf = _cpf()
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": nome, "pin": "4321", "email": email, "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CRI["users"].append(d["user"]["user_id"])
    return cpf, d["session_token"], d["user"]["user_id"]


def _antiga(role="user"):
    uid = f"user_t144{uuid.uuid4().hex[:8]}"
    email = f"test_iter144_{uuid.uuid4().hex[:8]}@exemplo.com"
    DB.users.insert_one({"user_id": uid, "email": email, "name": "TEST_Iter144 Antiga", "role": role, "provider": "email", "created_at": datetime.now(timezone.utc)})
    CRI["users"].append(uid)
    return uid, email


def _plantar(uid, cod="135790"):
    DB.pin_reset_codes.insert_one({"user_id": uid, "code_hash": _hash(cod), "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
                                   "used_at": None, "tentativas": 0, "created_at": datetime.now(timezone.utc) + timedelta(seconds=1)})
    return cod


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for uid in CRI["users"]:
        for c in ("pin_reset_codes", "user_sessions", "espaco_ativo"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    for oid in CRI["offices"]:
        DB.office_members.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})


# perfil-inicial: primeira vez 200, segunda 409 PF-01
class TestPerfilInicial:
    def test_primeira_200_segunda_409(self):
        _, tok, uid = _criar()
        h = {"Authorization": f"Bearer {tok}"}
        r1 = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=h, timeout=30)
        assert r1.status_code == 200 and r1.json() == {"ok": True, "perfil": "escritorio"}
        assert DB.users.find_one({"user_id": uid})["perfil_inicial"] == "escritorio"
        r2 = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "PF-01"
        assert DB.users.find_one({"user_id": uid})["perfil_inicial"] == "escritorio"
        me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30)
        assert me.status_code == 200 and me.json().get("perfil_inicial") == "escritorio"

    def test_perfil_invalido_422(self):
        _, tok, _ = _criar()
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "admin"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        assert r.status_code == 422


# conta antiga sem CPF: pedir/confirmar com e-mail grava o CPF; depois CPF+PIN entra na mesma conta
class TestContaAntiga:
    def test_liga_cpf_e_entra_mesma_conta(self):
        uid, email = _antiga()
        cpf = _cpf()
        r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": cpf, "email": email.upper()}, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert DB.pin_reset_codes.count_documents({"user_id": uid}) == 1  # código gerado para a conta antiga
        cod = _plantar(uid)
        bad = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": "000001", "pin": "2468", "email": email}, timeout=30)
        assert bad.status_code == 400 and not DB.users.find_one({"user_id": uid}).get("cpf")
        ok = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": cod, "pin": "2468", "email": email}, timeout=30)
        assert ok.status_code == 200, ok.text
        assert DB.users.find_one({"user_id": uid})["cpf"] == cpf
        e = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}", "pin": "2468"}, timeout=30)
        assert e.status_code == 200 and e.json()["user"]["user_id"] == uid
        reuse = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": cod, "pin": "1111", "email": email}, timeout=30)
        assert reuse.status_code == 400  # código de uso único

    def test_cpf_de_outra_conta_nao_vincula(self):
        cpf_b, _, uid_b = _criar()
        uid, email = _antiga()
        r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": cpf_b, "email": email}, timeout=30)
        assert r.status_code == 200
        assert DB.pin_reset_codes.count_documents({"user_id": uid}) == 0
        cod = _plantar(uid)
        c = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf_b, "codigo": cod, "pin": "2468", "email": email}, timeout=30)
        assert c.status_code == 400
        assert not DB.users.find_one({"user_id": uid}).get("cpf")
        e = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf_b, "pin": "4321"}, timeout=30)
        assert e.status_code == 200 and e.json()["user"]["user_id"] == uid_b  # PIN da outra conta não mudou

    def test_admin_nunca_vinculado(self):
        uid, email = _antiga(role="admin")
        cpf = _cpf()
        requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": cpf, "email": email}, timeout=30)
        assert DB.pin_reset_codes.count_documents({"user_id": uid}) == 0
        cod = _plantar(uid)
        c = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": cod, "pin": "2468", "email": email}, timeout=30)
        assert c.status_code == 400 and not DB.users.find_one({"user_id": uid}).get("cpf")

    def test_cpf_invalido_ou_sem_email_nao_gera(self):
        uid, email = _antiga()
        requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": "11111111111", "email": email}, timeout=30)
        requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": _cpf(), "email": None}, timeout=30)
        assert DB.pin_reset_codes.count_documents({"user_id": uid}) == 0

    def test_conta_com_cpf_nao_e_trocada_por_email(self):
        cpf_a, _, uid_a = _criar(email=f"test_iter144_{uuid.uuid4().hex[:8]}@exemplo.com")
        em = DB.users.find_one({"user_id": uid_a})["email"]
        novo = _cpf()
        requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": novo, "email": em}, timeout=30)
        assert DB.pin_reset_codes.count_documents({"user_id": uid_a}) == 0
        assert DB.users.find_one({"user_id": uid_a})["cpf"] == cpf_a


# convite: conta CPF+PIN com o e-mail do convite aceita, vira membro; perfil-inicial depois -> 409
class TestConvite:
    def test_aceitar_vira_membro(self):
        oid = f"of_t144{uuid.uuid4().hex[:6]}"
        DB.offices.insert_one({"office_id": oid, "name": "TEST_Escritorio Iter144", "kind": "escritorio", "owner_user_id": "user_b97dfe64915f", "active": True, "created_at": datetime.now(timezone.utc)})
        CRI["offices"].append(oid)
        email = f"test_iter144_conv_{uuid.uuid4().hex[:6]}@exemplo.com"
        tok_inv = "TEST_" + uuid.uuid4().hex
        DB.office_members.insert_one({"user_id": None, "email": email, "role": "advogado", "status": "convidado", "invited_by": "user_b97dfe64915f",
                                      "created_at": datetime.now(timezone.utc), "office_id": oid, "invite_token": tok_inv})
        v = requests.get(f"{BASE}/convites/{tok_inv}", timeout=30)
        assert v.json()["estado"] == "valido" and v.json()["escritorio"] == "TEST_Escritorio Iter144"
        _, tok, uid = _criar(email=email)
        h = {"Authorization": f"Bearer {tok}"}
        a = requests.post(f"{BASE}/convites/{tok_inv}/aceitar", headers=h, timeout=30)
        assert a.status_code == 200 and a.json()["office_id"] == oid
        assert DB.users.find_one({"user_id": uid})["perfil_inicial"] == "membro"
        assert DB.office_members.find_one({"office_id": oid, "user_id": uid})["status"] == "ativo"
        p = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
        assert p.status_code == 409
