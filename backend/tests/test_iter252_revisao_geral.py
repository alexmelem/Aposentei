# Iter252: revisão geral — login CPF+senha/PIN, equipe, catálogo, /admin/canais, CRM + WhatsApp Z-API, Evolution removido, simulação, relatório grátis, /baixar
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + '/api'


def _h(t):
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "998.569.829-01", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def equipe():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def dono():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login dono falhou {r.status_code}")
    return r.json()["session_token"]


# ---- Auth
class TestAuth:
    def test_senha_entrar_ok(self, cli):
        me = requests.get(f"{API}/auth/me", headers=_h(cli), timeout=30)
        assert me.status_code == 200 and me.json()["email"] == "teste@inssfacil.com"

    def test_senha_entrar_errada(self):
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "11144477735", "senha": "nada_TEST"}, timeout=30)
        assert r.status_code in (401, 400), r.text

    def test_pin_entrar_ok(self):
        r = requests.post(f"{API}/auth/pin/entrar", json={"cpf": "99856982901", "pin": "0482"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("session_token")

    def test_admin_login_me(self, equipe):
        me = requests.get(f"{API}/auth/me", headers=_h(equipe), timeout=30).json()
        assert me["role"] == "admin"

    def test_dono_master_login(self):
        r = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
        assert r.status_code == 200, r.text


# ---- Catálogo, créditos, admin
class TestCatalogoAdmin:
    def test_catalogo(self):
        r = requests.get(f"{API}/catalogo", timeout=30)
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), (dict, list)) and len(r.json()) > 0

    def test_credits(self, cli):
        r = requests.get(f"{API}/credits", headers=_h(cli), timeout=30)
        assert r.status_code == 200, r.text

    def test_servico_pagina(self, cli):
        r = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=_h(cli), timeout=30)
        assert r.status_code == 200, r.text

    def test_admin_canais(self, equipe):
        r = requests.get(f"{API}/admin/canais?dias=3650", headers=_h(equipe), timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert {c["canal"] for c in j["canais"]} >= {"site", "web", "android", "ios", ""}
        assert j["total"]["cadastros"] == sum(c["cadastros"] for c in j["canais"])

    def test_admin_canais_proibido_cliente(self, cli):
        assert requests.get(f"{API}/admin/canais", headers=_h(cli), timeout=30).status_code in (401, 403)


# ---- Página pública /baixar
class TestBaixar:
    def test_baixar(self):
        r = requests.get(f"{API}/baixar", timeout=30)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        t = r.text
        assert "Usar no navegador" in t and "Google Play" in t and "App Store" in t
        assert "/api/web/?origem=site" in t

    def test_baixar_link_usa_dominio_publico(self):
        # o botão "Usar no navegador" deve apontar para o domínio público (não para o host interno do cluster)
        t = requests.get(f"{API}/baixar", timeout=30).text
        assert f'href="{API}/web/?origem=site"' in t, [x for x in t.split('"') if "/api/web/?" in x]


# ---- Evolution removido / WhatsApp Z-API
class TestWhatsApp:
    @pytest.mark.parametrize("method,path", [("post", "/office/whatsapp/evolution"), ("get", "/office/whatsapp/evolution"),
                                             ("post", "/whatsapp/evolution/entrada/x/y"), ("post", "/evolution/webhook")])
    def test_evolution_404(self, dono, method, path):
        r = getattr(requests, method)(f"{API}{path}", headers=_h(dono), timeout=30)
        assert r.status_code in (404, 405), f"{path} -> {r.status_code}"

    def test_whatsapp_estado_neutro(self, dono):
        r = requests.get(f"{API}/office/whatsapp", headers=_h(dono), timeout=30)
        if r.status_code == 402:
            pytest.skip("crm_inativo")
        assert r.status_code == 200, r.text
        j = r.json()
        low = r.text.lower()
        assert "evolution" not in low and "sem_credito" not in low
        assert j["provedor"] in (None, "zapi")


# ---- CRM (funil, tarefa, nota) — dono de escritório
def _limpar_cli(cid):  # não há rota de exclusão de cliente do CRM: remove o registro TEST_ criado, pelo id
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    d = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    d.office_crm_contatos.delete_many({"client_id": cid}); d.office_crm_tarefas.delete_many({"client_id": cid}); d.office_clients.delete_one({"client_id": cid})


class TestCRM:
    def test_crm_fluxo(self, dono):
        es = requests.get(f"{API}/espacos", headers=_h(dono), timeout=30).json()["espacos"]
        assert es, "dono sem espaço"
        oid = es[0]["office_id"]
        assert requests.post(f"{API}/espacos/ativo", json={"office_id": oid}, headers=_h(dono), timeout=30).status_code == 200
        st = requests.get(f"{API}/office/crm/estado", headers=_h(dono), timeout=30)
        assert st.status_code == 200, st.text
        if not st.json()["ativo"]:
            pytest.skip(f"CRM inativo: {st.json()}")
        f = requests.get(f"{API}/office/crm/funil", headers=_h(dono), timeout=30)
        assert f.status_code == 200, f.text
        fj = f.json()
        etapas = [e["key"] for e in (fj.get("etapas") or fj.get("colunas") or [])]
        assert len(etapas) >= 2, str(fj)[:300]
        c = requests.post(f"{API}/office/crm/clientes", json={"name": "TEST_Cliente CRM 252", "whatsapp": "11999990000"}, headers=_h(dono), timeout=30)
        assert c.status_code in (200, 201), c.text
        cid = c.json().get("client_id") or (c.json().get("cliente") or {}).get("client_id")
        assert cid
        p = requests.patch(f"{API}/office/crm/clientes/{cid}", json={"etapa": etapas[1]}, headers=_h(dono), timeout=30)
        assert p.status_code == 200, p.text
        n = requests.post(f"{API}/office/crm/clientes/{cid}/contatos", json={"tipo": "nota", "texto": "TEST_nota"}, headers=_h(dono), timeout=30)
        assert n.status_code in (200, 201), n.text
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(dono), timeout=30)
        assert g.status_code == 200 and "TEST_nota" in g.text
        prazo = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        t = requests.post(f"{API}/office/crm/tarefas", json={"titulo": "TEST_tarefa 252", "client_id": cid, "prazo": prazo, "lembrete_email": False}, headers=_h(dono), timeout=30)
        assert t.status_code in (200, 201), t.text
        tid = t.json().get("tarefa_id") or (t.json().get("tarefa") or {}).get("tarefa_id")
        assert tid
        assert requests.patch(f"{API}/office/crm/tarefas/{tid}", json={"feito": True}, headers=_h(dono), timeout=30).status_code == 200
        assert requests.delete(f"{API}/office/crm/tarefas/{tid}", headers=_h(dono), timeout=30).status_code == 200
        lst = requests.get(f"{API}/office/crm/tarefas", headers=_h(dono), timeout=30)
        assert lst.status_code == 200 and tid not in lst.text
        _limpar_cli(cid)
        for path in ("/office/crm/painel", "/office/crm/respostas", "/office/crm/avisos", "/office/crm/disparos", "/office/whatsapp/conversas"):
            r = requests.get(f"{API}{path}", headers=_h(dono), timeout=30)
            assert r.status_code == 200, f"{path} {r.status_code} {r.text[:200]}"


# ---- Simulação (entrada manual) e relatório grátis
class TestSimulacaoRelatorio:
    SIM = {"sexo": "F", "nascimento": "1966-05-10", "tc_anos": 28, "tc_meses": 3, "tc_ec_anos": 22, "tc_ec_meses": 0, "continua": True, "media_centavos": 350000}

    def test_simulacao_admin(self, equipe):
        r = requests.post(f"{API}/simulacao/consumidor", json=self.SIM, headers=_h(equipe), timeout=60)
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), dict) and r.json()

    def test_simulacao_cliente(self, cli):
        r = requests.post(f"{API}/simulacao/consumidor", json=self.SIM, headers=_h(cli), timeout=60)
        assert r.status_code in (200, 402), r.text

    def test_simulacao_invalida(self, equipe):
        r = requests.post(f"{API}/simulacao/consumidor", json={**self.SIM, "nascimento": "1966-13-40"}, headers=_h(equipe), timeout=30)
        assert r.status_code == 422

    def test_relatorio_pdf_gratis(self, cli):
        c0 = requests.get(f"{API}/credits", headers=_h(cli), timeout=30).json()
        r = requests.post(f"{API}/relatorio", json={"titulo": "TEST_Relatorio 252", "servico": "simulacao", "linhas": ["Linha 1", "Linha 2"]}, headers=_h(cli), timeout=30)
        assert r.status_code == 200, r.text
        rid = r.json()["rel_id"]
        pdf = requests.get(f"{API}/relatorio/{rid}/pdf", headers=_h(cli), timeout=60)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        c1 = requests.get(f"{API}/credits", headers=_h(cli), timeout=30).json()
        assert c0 == c1, "relatório sem IA não deveria consumir créditos"
