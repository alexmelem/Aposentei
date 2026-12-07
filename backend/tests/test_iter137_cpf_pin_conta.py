"""Iter137: entrada sempre CPF + PIN (criar conta na mesma tela, entrar, bloqueio, esqueci PIN) + reteste iter136
(curadoria aprovar->recusar, exigência do escritório: EX-06, EX-07, texto 'apresenta'/'Requer').
Limpa só o que cria: users/user_sessions/contas_cpf_ip (IP falso de teste), pecas TEST_, base_aprovacoes AT-01."""
import os
import random
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import requests

from test_iter123_servicos_perfis import BASE, DB

TIP = f"10.137.{random.randint(1, 250)}.{random.randint(1, 250)}"  # IP falso de teste (X-Forwarded-For)
H = {"X-Forwarded-For": TIP}
CRIADOS = {"uids": [], "pecas": [], "ips": [TIP], "aprov": []}
EST = {}


def cpf_valido(prefixo="999"):
    while True:
        b = prefixo + "".join(str(random.randint(0, 9)) for _ in range(9 - len(prefixo)))
        d = [int(x) for x in b]
        for n in (9, 10):
            d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
        s = "".join(map(str, d))
        if s != s[0] * 11 and not DB.users.find_one({"cpf": s}):
            return s


def criar(payload, headers=H):
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json=payload, headers=headers, timeout=30)
    if r.status_code == 200:
        CRIADOS["uids"].append(r.json()["user"]["user_id"])
    return r


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for u in CRIADOS["uids"]:
        DB.users.delete_one({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
        DB.pin_reset_codes.delete_many({"user_id": u})
    for ip in CRIADOS["ips"]:
        DB.contas_cpf_ip.delete_many({"ip": ip})
    for p in CRIADOS["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    for t, c in CRIADOS["aprov"]:
        DB.base_aprovacoes.delete_one({"tipo": t, "codigo": c})


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# --- Criar conta com CPF + nome + PIN
class TestCriarConta:
    def test_criar_com_email(self):
        cpf = cpf_valido()
        em = f"test_it137_{uuid.uuid4().hex[:6]}@example.com"
        r = criar({"cpf": cpf, "nome": "TEST_ It137 Com Email", "pin": "4821", "email": em, "aceite": True})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["session_token"] and d["user"]["email"] == em and d["user"]["provider"] == "cpf_pin"
        me = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {d['session_token']}"}, timeout=30)
        assert me.status_code == 200 and me.json()["user_id"] == d["user"]["user_id"], me.text
        EST["cpf1"] = cpf

    def test_cpf_repetido_409(self):
        fmt = EST["cpf1"]
        fmt = f"{fmt[:3]}.{fmt[3:6]}.{fmt[6:9]}-{fmt[9:]}"
        r = criar({"cpf": fmt, "nome": "TEST_ It137 Repetido", "pin": "4821", "aceite": True})
        assert r.status_code == 409 and r.json()["detail"] == "cpf_ja_cadastrado", r.text

    def test_cpf_invalido_400(self):
        r = criar({"cpf": "99912345600", "nome": "TEST_ It137 Inv", "pin": "4821", "aceite": True})
        assert r.status_code == 400 and r.json()["detail"] == "cpf_invalido", r.text
        r = criar({"cpf": "11111111111", "nome": "TEST_ It137 Inv", "pin": "4821", "aceite": True})
        assert r.status_code == 400 and r.json()["detail"] == "cpf_invalido", r.text

    def test_sem_aceite_400(self):
        r = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 SemAceite", "pin": "4821", "aceite": False})
        assert r.status_code == 400 and r.json()["detail"] == "aceite_termos_obrigatorio", r.text

    @pytest.mark.parametrize("pin", ["123", "1234567", "12a4", ""])
    def test_pin_fora_422(self, pin):
        r = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 Pin", "pin": pin, "aceite": True})
        assert r.status_code == 422, r.text

    def test_email_invalido_400(self):
        r = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 Email", "pin": "4821", "email": "nao-e-email", "aceite": True})
        assert r.status_code == 400 and r.json()["detail"] == "email_invalido", r.text

    def test_sem_email_200(self):
        cpf = cpf_valido()
        r = criar({"cpf": cpf, "nome": "TEST_ It137 Sem Email", "pin": "135790", "aceite": True})
        assert r.status_code == 200, r.text
        EST["cpf_se"] = cpf

    def test_segunda_conta_sem_email_200(self):
        """Duas pessoas sem e-mail: o índice único de users.email não pode travar a segunda (email "")."""
        cpf = cpf_valido()
        r = criar({"cpf": cpf, "nome": "TEST_ It137 Sem Email 2", "pin": "135790", "email": None, "aceite": True})
        print("segunda sem e-mail:", r.status_code, r.text[:200])
        assert r.status_code == 200, r.text

    def test_entrar_com_cpf_pin(self):
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": EST["cpf_se"], "pin": "135790"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["user"]["cpf"] == EST["cpf_se"] and r.json()["session_token"]

    def test_complete_phone_sem_email(self):
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": EST["cpf_se"], "pin": "135790"}, timeout=30)
        tok = {"Authorization": f"Bearer {r.json()['session_token']}"}
        r = requests.put(f"{BASE}/auth/me/contact", json={"name": "TEST_ It137 Sem Email", "phone": "11987654321"}, headers=tok, timeout=30)
        assert r.status_code == 200 and r.json()["phone"], r.text

    def test_cinco_pins_errados_bloqueiam(self):
        cpf = EST["cpf_se"]
        for _ in range(5):
            assert requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "000000"}, timeout=30).status_code == 401
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "135790"}, timeout=30)
        assert r.status_code == 401 and r.json()["detail"] == "credenciais_invalidas", r.text

    def test_esqueci_pin_reset(self):
        """Pedir código (sempre ok) + confirmar com código plantado troca o PIN e desbloqueia."""
        cpf = EST["cpf1"]
        assert requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": cpf}, timeout=30).json() == {"ok": True}
        assert requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": "00000000000"}, timeout=30).json() == {"ok": True}
        import server  # hash do código igual ao backend
        u = DB.users.find_one({"cpf": cpf}, {"user_id": 1})
        from datetime import datetime, timedelta, timezone
        DB.pin_reset_codes.insert_one({"user_id": u["user_id"], "code_hash": server._pin_reset_hash("246810"), "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
                                       "used_at": None, "tentativas": 0, "created_at": datetime.now(timezone.utc) + timedelta(seconds=1)})
        r = requests.post(f"{BASE}/auth/pin/redefinir/confirmar", json={"cpf": cpf, "codigo": "246810", "pin": "97531"}, timeout=30)
        assert r.status_code == 200, r.text
        assert requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "97531"}, timeout=30).status_code == 200

    def test_rate_limit_ip_falsificavel(self):
        """O limite de 10 contas/h usa o 1º X-Forwarded-For (o cliente escolhe). Informativo: mostra se troca de IP falso escapa do 429."""
        ip2 = f"10.237.{random.randint(1, 250)}.{random.randint(1, 250)}"
        CRIADOS["ips"].append(ip2)
        ok = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 RL0", "pin": "4821", "aceite": True})
        assert ok.status_code == 200, ok.text
        real = DB.contas_cpf_ip.find_one(sort=[("em", -1)])["ip"]  # o servidor usa o IP real (_ac_ip), não o 1º X-Forwarded-For
        CRIADOS["ips"].append(real)
        DB.contas_cpf_ip.insert_many([{"ip": real, "em": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)} for _ in range(10)])
        r = criar({"cpf": "99912345600", "nome": "TEST_ It137 RL", "pin": "4821", "aceite": True})
        assert r.status_code == 400  # cpf inválido sai antes do limite
        r = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 RL", "pin": "4821", "aceite": True})
        assert r.status_code == 429, r.text
        r2 = criar({"cpf": cpf_valido(), "nome": "TEST_ It137 RL2", "pin": "4821", "email": f"test_it137rl_{uuid.uuid4().hex[:6]}@example.com", "aceite": True}, headers={"X-Forwarded-For": ip2})
        assert r2.status_code == 429, r2.text  # X-Forwarded-For inventado não escapa do limite


# --- Cliente existente teste@inssfacil.com
class TestClienteExistente:
    def test_teste_entra_com_cpf_pin(self):
        u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "cpf": 1})
        if not u.get("cpf"):
            pytest.skip("teste@inssfacil.com sem CPF")
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": u["cpf"], "pin": "0482"}, timeout=30)
        assert r.status_code == 200 and r.json()["user"]["email"] == "teste@inssfacil.com", r.text


# --- Reteste iter136: curadoria
class TestCuradoria:
    @pytest.mark.skip(reason="iter138: curadoria agora é real; não gravar em db.base_aprovacoes (aprovar/recusar mudaria a base em produção)")
    def test_aprovar_e_recusar_volta_na_hora(self):
        adm = _login("equipe@inssfacil.com", "EquipeINSS2026")
        lst = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        cit0 = lst["atos_citaveis"]
        prop = next(x for x in lst["itens"] if x["tipo"] == "ato" and x["codigo"] == "AT-01")["proposta"]
        CRIADOS["aprov"].append(("ato", "AT-01"))
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": prop}, headers=adm, timeout=60)
        assert r.status_code == 200 and r.json()["atos_citaveis"] == cit0 + 1, r.text
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "recusar", "campos": {}}, headers=adm, timeout=60)
        assert r.status_code == 200 and r.json()["atos_citaveis"] == cit0, r.text
        r = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        assert r["atos_citaveis"] == cit0

    def test_data_invalida_texto(self):
        adm = _login("equipe@inssfacil.com", "EquipeINSS2026")
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": {
            "numero": "8.213", "data": "24/07/1991", "vigencia_inicio": "1991-07-25", "fonte": "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"}, "autorizacao": {"curador": "TEST_curador", "parecer": "TEST_parecer de validacao"}}, headers=adm, timeout=30)  # iter182: CU-04 exige autorização
        assert r.status_code == 422 and r.json()["detail"]["texto"] == "Datas no formato AAAA-MM-DD.", r.text


# --- Reteste iter136: exigência do escritório
OFF = "of_a9afc3c07a08"  # Escritório Teste Desativar (test_owner_desat)


class TestExigenciaEscritorio:
    @pytest.fixture(scope="class")
    @staticmethod
    def esc():
        return {**_login("test_owner_desat@exemplo.com", "Teste123!"), "X-Office-Id": OFF}

    @pytest.fixture(scope="class")
    @staticmethod
    def pid():
        base = DB.pecas.find_one({"tipo": "recurso_guiado"}, {"_id": 0, "exigencias": 0})
        p = f"TEST_pc_{uuid.uuid4().hex[:8]}"
        DB.pecas.insert_one({**base, "peca_id": p, "user_id": "user_b97dfe64915f", "office_id": OFF, "case_id": None, "validada": False})
        CRIADOS["pecas"].append(p)
        return p

    def test_nao_validada_409_ex06(self, esc, pid):
        r = requests.post(f"{BASE}/office/pecas/{pid}/exigencia", data={"texto": "O INSS pede a CTPS e o PPP, prazo de 30 dias"}, headers=esc, timeout=60)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EX-06", r.text

    def test_decima_primeira_429_ex07(self, esc, pid):
        DB.pecas.update_one({"peca_id": pid}, {"$set": {"validada": True, "exigencias": [{"id": f"ex_t{i}"} for i in range(10)]}})
        r = requests.post(f"{BASE}/office/pecas/{pid}/exigencia", data={"texto": "O INSS pede a CTPS e o PPP, prazo de 30 dias"}, headers=esc, timeout=60)
        assert r.status_code == 429 and r.json()["detail"]["codigo"] == "EX-07", r.text

    def test_resposta_apresenta_requer(self, esc, pid):
        DB.pecas.update_one({"peca_id": pid}, {"$set": {"exigencias": []}})
        r = requests.post(f"{BASE}/office/pecas/{pid}/exigencia", data={"texto": "O INSS pede a CTPS com todos os vínculos e o PPP da empresa X, prazo de 30 dias"}, headers=esc, timeout=150)
        assert r.status_code == 200, r.text
        txt = r.json()["resposta"]
        print(txt[:600])
        assert "apresenta " in txt and "Requer " in txt and "apresento" not in txt and "Peço" not in txt
