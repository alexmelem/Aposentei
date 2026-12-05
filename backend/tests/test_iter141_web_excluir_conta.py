"""Iter141: página pública /api/conheca (novas seções/FAQ, sem 'sem mensalidade' absoluto, sem e-mail/senha) e
/api/excluir-conta com CPF + PIN (usuários TEST_ criados por /auth/pin/criar-conta e apagados no fim, por user_id)."""
import json, os, random, re, sys, html as _html
import pytest
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

CRIADOS = {"users": [], "cpfs": []}


def cpf_valido():
    while True:
        d = [random.randint(0, 9) for _ in range(9)]
        if len(set(d)) > 1:
            break
    for n in (9, 10):
        d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
    return "".join(map(str, d))


def criar(pin="4826"):
    cpf = cpf_valido()
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_ Exclusao Web", "pin": pin, "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    CRIADOS["cpfs"].append(cpf)
    return cpf, uid


def post(cpf, pin="", confirm="1"):
    r = requests.post(f"{BASE}/excluir-conta", data={"cpf": cpf, "pin": pin, "confirm": confirm}, timeout=30)
    assert r.status_code == 200
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", r.text)))


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for uid in CRIADOS["users"]:
        DB.users.delete_one({"user_id": uid})
        DB.deletion_requests.delete_many({"user_id": uid})
        DB.audit_log.delete_many({"user_id": uid})
    for c in CRIADOS["cpfs"]:
        DB.web_delete_attempts.delete_many({"cpf": c})


def texto_conheca():
    t = requests.get(f"{BASE}/conheca", timeout=30).text
    vis = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S))))
    return t, vis


# Landing pública
class TestConheca:
    def test_secoes_novas(self):
        t, vis = texto_conheca()
        assert "Recurso guiado: você no comando" in vis
        for s in ("Questionário curto", "Leia antes de emitir", "Documentos e protocolo", "Exigência e prazos"):
            assert s in vis
        assert "Para escritórios, advogados, contadores e empresas" in vis
        assert "Marca própria" in vis and "Sua marca nos documentos" in vis

    def test_faq_pin(self):
        t, vis = texto_conheca()
        for q in ("Como eu entro no app?", "Esqueci o PIN. E agora?", "O app faz o meu recurso?"):
            assert f"<summary>{q}</summary>" in t
        assert "CPF e um PIN" in vis

    def test_sem_mensalidade_absoluto(self):
        t, vis = texto_conheca()
        assert not re.search(r"sem mensalidade|não há mensalidade", t, flags=re.I), re.findall(r".{60}(?:sem mensalidade|não há mensalidade).{40}", t, flags=re.I)

    def test_sem_login_email_senha(self):
        t, vis = texto_conheca()
        assert not re.search(r"(entr\w+|login|acess\w+) com (o )?(seu )?e-mail", vis, flags=re.I)
        assert "e-mail e senha" not in vis.lower()


# Exclusão de conta pela internet
class TestExcluirConta:
    def test_pagina_cpf_pin(self):
        t = requests.get(f"{BASE}/excluir-conta", timeout=30).text
        assert "name='cpf'" in t and "name='pin'" in t
        assert "name='email'" not in t and "name='password'" not in t

    def test_pin_correto_exclui(self):
        cpf, uid = criar("4826")
        txt = post(f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}", "4826")
        assert "Pedido recebido. O acesso à conta foi encerrado" in txt
        u = DB.users.find_one({"user_id": uid})
        assert u.get("deletion_requested_at") is not None
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "4826"}, timeout=30)
        assert r.status_code == 401

    def test_pin_errado_e_bloqueio(self):
        cpf, uid = criar("7391")
        for _ in range(5):
            assert "CPF ou PIN incorretos." in post(cpf, "1111")
        txt = post(cpf, "7391")
        assert "Muitas tentativas" in txt
        assert DB.users.find_one({"user_id": uid}).get("deletion_requested_at") is None

    def test_sem_pin_generico_registra(self):
        cpf, uid = criar("5083")
        txt = post(cpf, "")
        assert "Se existir uma conta com esse CPF" in txt
        assert DB.deletion_requests.find_one({"user_id": uid, "status": "confirmar_com_titular"})
        assert DB.users.find_one({"user_id": uid}).get("deletion_requested_at") is None
        # CPF inexistente: mesma mensagem
        assert "Se existir uma conta com esse CPF" in post(cpf_valido(), "")

    def test_sem_confirmacao_e_cpf_invalido(self):
        assert "Marque a confirmação" in post("12345678901", "1234", confirm="")
        assert "11 números" in post("123", "1234")

    def test_admin_nunca_excluido(self):
        cpf, uid = criar("6142")
        DB.users.update_one({"user_id": uid}, {"$set": {"role": "admin"}})  # só o usuário TEST_ criado aqui
        assert "CPF ou PIN incorretos." in post(cpf, "6142")
        assert "Se existir uma conta" in post(cpf, "")
        u = DB.users.find_one({"user_id": uid})
        assert u.get("deletion_requested_at") is None
        assert not DB.deletion_requests.find_one({"user_id": uid})


# Reteste iter140: guarda de contraste da cor da marca (MA-02)
class TestCorMarca:
    def test_cor_clara_422_e_escura_ok(self):
        S = json.load(open("/tmp/it133_ui.json"))
        tok = requests.post(f"{BASE}/auth/login", json={"email": S["o_email"], "password": "TEST_senha123"}, timeout=30).json()["session_token"]
        h = {"Authorization": f"Bearer {tok}"}
        orig = DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "brand_color": 1}).get("brand_color")
        try:
            for c in ("#FFF59D", "#FFFFFF", "#FFEB3B", "#B3E5FC"):
                r = requests.post(f"{BASE}/office/marca", json={"cor": c}, headers=h, timeout=30)
                assert r.status_code == 422, (c, r.status_code, r.text)
                d = r.json()["detail"]
                assert d["codigo"] == "MA-02" and "clara demais" in d["texto"], d
            assert DB.offices.find_one({"office_id": S["office_id"]})["brand_color"] == orig
            for c in ("#1F5A8B", "#000000", "#B42318"):
                r = requests.post(f"{BASE}/office/marca", json={"cor": c}, headers=h, timeout=30)
                assert r.status_code == 200, (c, r.text)
            assert requests.get(f"{BASE}/office/marca", headers=h, timeout=30).json()["cor"] == "#B42318"
            assert requests.post(f"{BASE}/office/marca", json={"cor": "azul"}, headers=h, timeout=30).status_code == 422
        finally:
            DB.offices.update_one({"office_id": S["office_id"]}, {"$set": {"brand_color": orig}})
