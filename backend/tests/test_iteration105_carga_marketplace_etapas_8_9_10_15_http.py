"""Iteration 105: carga oficial (salário mínimo aprovado), marketplace encerrado (410), Etapas 8/9/10 e 15 via URL pública."""
import os
import uuid

import pytest
import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l and not l.startswith("#"))
BASE = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/") + "/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
S = {}
TERMO = "Original extraviado pelo titular; cópia simples guardada e conferida por duas pessoas da equipe."


def _signup(tag):
    email = f"test_it105_{tag}_{uuid.uuid4().hex[:6]}@example.org"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Senha12345!", "name": f"TEST It105 {tag}", "phone": "11987654321", "accept_terms": True})
    assert r.status_code == 200, r.text
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["users"], S["offices"] = [], []
    for tag, kind in (("own", "escritorio"), ("emp", "empresa")):
        email, h = _signup(tag)
        r = requests.post(f"{BASE}/offices", json={"name": f"TEST It105 {kind}", "kind": kind}, headers=h)
        assert r.status_code == 200, r.text
        oid = r.json()["office_id"]
        S["users"].append(email)
        S["offices"].append(oid)
        S[kind] = {**h, "X-Office-Id": oid}
    S["cliente"] = _login("teste@inssfacil.com", "teste123")
    S["admin"] = _login("equipe@inssfacil.com", "EquipeINSS2026")
    S["desat"] = _login("test_owner_desat@exemplo.com", "Teste123!")
    r = requests.post(f"{BASE}/office/cases", json={"title": "TEST It105 caso"}, headers=S["escritorio"])
    assert r.status_code == 200, r.text
    S["case"] = r.json()["case_id"]
    yield
    for oid in S["offices"]:
        for c in ("office_cases", "case_events", "office_members", "credit_grants", "consumos", "invoice_lines", "billing_orders", "subscriptions",
                  "paper_receipts", "sensitive_consents", "offices", "read_log", "artifacts", "artifact_versions"):
            DB[c].delete_many({"office_id": oid})
    for e in S["users"]:
        DB.users.delete_one({"email": e})


# --- Carga oficial: salário mínimo aprovado pela equipe; teto continua em quarentena
class TestNormas:
    def test_salario_minimo_vigente(self):
        r = requests.get(f"{BASE}/normas/salario_minimo", params={"competencia": "2026-03"}, headers=S["cliente"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["valor"] in ("1621.00", "1621")
        assert "12.797" in d.get("norma", ""), d

    def test_salario_minimo_2024(self):
        r = requests.get(f"{BASE}/normas/salario_minimo", params={"competencia": "2024-06"}, headers=S["cliente"])
        assert r.status_code == 200 and r.json()["valor"].startswith("1412"), r.text

    def test_teto_continua_quarentena(self):
        r = requests.get(f"{BASE}/normas/teto_contribuicao", params={"competencia": "2026-03"}, headers=S["cliente"])
        assert r.status_code == 422 and r.json()["detail"]["lacuna"] == "teto_contribuicao"


# --- Marketplace encerrado: rotas 410; novo escopo 200
@pytest.mark.parametrize("path", ["/mural", "/lawyers", "/pro/status", "/doctor/orders", "/appointments", "/admin/lawyers"])
def test_marketplace_410(path):
    r = requests.get(f"{BASE}{path}", headers=S["admin"])
    assert r.status_code == 410 and r.json()["detail"] == "marketplace_encerrado", (path, r.status_code, r.text[:200])


def test_novo_escopo_200():
    assert requests.get(f"{BASE}/office/billing", headers=S["desat"]).status_code == 200
    assert requests.get(f"{BASE}/catalogo", headers=S["desat"]).status_code == 200
    assert requests.get(f"{BASE}/credits", headers=S["cliente"]).status_code == 200


# --- Etapa 8: captura e papel
class TestCaptura:
    def test_hibrido(self):
        r = requests.post(f"{BASE}/office/captura/avaliar", json={"paginas": [{"texto_nativo": True}, {"camada_ocr": True, "confianca_bruta": "0.99"}]}, headers=S["escritorio"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["arquivo"] == "hibrido"
        assert d["paginas"][1]["confianca"] == "0.85"
        assert d["paginas"][0]["natureza"] == "nativo" and d["paginas"][1]["natureza"] == "camada_invisivel"

    def test_papel_devolucao(self):
        r = requests.post(f"{BASE}/office/papel/recebimento", json={"case_id": S["case"], "documentos": ["CTPS"], "folhas": 10, "entregue_por": "TEST Titular"}, headers=S["escritorio"])
        assert r.status_code == 200, r.text
        rid = r.json()["receipt_id"]
        outros = {"folhas_conferidas": True, "identidade_do_recebedor": True, "termo_de_devolucao_assinado": True}
        r = requests.post(f"{BASE}/office/papel/{rid}/devolucao", json={"portoes": outros}, headers=S["escritorio"])
        assert r.status_code == 409 and "copia_conferida" in r.text
        r = requests.post(f"{BASE}/office/papel/{rid}/devolucao", json={"portoes": outros, "termo_excecao": "curto"}, headers=S["escritorio"])
        assert r.status_code == 409
        r = requests.post(f"{BASE}/office/papel/{rid}/devolucao", json={"portoes": outros, "termo_excecao": TERMO}, headers=S["escritorio"])
        assert r.status_code == 200 and r.json()["liberada"] is True and r.json()["por_excecao"] is True, r.text
        r = requests.post(f"{BASE}/office/papel/{rid}/devolucao", json={"portoes": outros, "termo_excecao": TERMO}, headers=S["escritorio"])
        assert r.status_code == 404  # já devolvido

    def test_recebimento_caso_alheio(self):
        r = requests.post(f"{BASE}/office/papel/recebimento", json={"case_id": S["case"], "documentos": ["CTPS"], "folhas": 1, "entregue_por": "TEST X"}, headers=S["empresa"])
        assert r.status_code in (403, 404), r.text


# --- Etapa 9: leitura dos 48 pontos, gate sensível, prova substituta
class TestLeitura:
    def test_cnis_48(self):
        r = requests.post(f"{BASE}/office/leitura", json={"documento": "CNIS", "leituras": {}}, headers=S["escritorio"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total"] == 48 and d["nulos"] == []
        assert all(v for v in d["estados"].values())

    def test_sensivel_sem_consent_403(self):
        r = requests.post(f"{BASE}/office/leitura", json={"documento": "CNIS", "leituras": {}, "dado_sensivel": True}, headers=S["escritorio"])
        assert r.status_code == 403 and r.json()["detail"] == "consentimento_sensivel_ausente"

    def test_sensivel_com_consent_200(self):
        c = requests.post(f"{BASE}/office/consentimento-sensivel", json={"case_id": S["case"], "finalidade": "Leitura do CNIS para o pedido", "aceite": True}, headers=S["escritorio"])
        assert c.status_code == 200, c.text
        r = requests.post(f"{BASE}/office/leitura", json={"documento": "CNIS", "leituras": {}, "dado_sensivel": True, "consent_id": c.json()["consent_id"]}, headers=S["escritorio"])
        assert r.status_code == 200 and r.json()["total"] == 48
        # consentimento de outro escritório não serve
        r2 = requests.post(f"{BASE}/office/leitura", json={"documento": "CNIS", "leituras": {}, "dado_sensivel": True, "consent_id": c.json()["consent_id"]}, headers=S["empresa"])
        assert r2.status_code == 403

    def test_consent_aceite_false_400(self):
        r = requests.post(f"{BASE}/office/consentimento-sensivel", json={"case_id": S["case"], "finalidade": "Leitura do CNIS para o pedido", "aceite": False}, headers=S["escritorio"])
        assert r.status_code == 400

    def test_consent_vencido_403(self):
        c = requests.post(f"{BASE}/office/consentimento-sensivel", json={"case_id": S["case"], "finalidade": "Leitura do CNIS para o pedido", "aceite": True, "valido_ate": "2020-01-01"}, headers=S["escritorio"])
        assert c.status_code == 200
        r = requests.post(f"{BASE}/office/leitura", json={"documento": "CNIS", "leituras": {}, "dado_sensivel": True, "consent_id": c.json()["consent_id"]}, headers=S["escritorio"])
        assert r.status_code == 403

    def test_prova_substituta(self):
        r = requests.post(f"{BASE}/office/prova-substituta", json={"periodos": [{"inicio": "1990-01-01", "fim": "1995-01-01", "tem_ppp": False}]}, headers=S["escritorio"])
        assert r.status_code == 200, r.text
        rotas = r.json()["periodos"][0]["rotas"]
        assert [x["rota"] for x in rotas] == [f"RP-0{i}" for i in range(1, 8)]
        assert all(x["garantida"] is False for x in rotas)
        assert r.json()["encerrado_por_falta_de_ppp"] is False


# --- Etapa 10: PPP e tempo especial
class TestPpp:
    def test_agente_fora_da_matriz(self):
        r = requests.post(f"{BASE}/office/ppp/analise", json={"periodos": [{"inicio": "2000-01-01", "fim": "2001-01-01", "agentes": [{"nome": "agente_inexistente_xyz"}]}]}, headers=S["escritorio"])
        assert r.status_code == 422 and "agente_fora_da_matriz" in r.text

    def test_nativo_10_nao_aplicavel(self):
        r = requests.post(f"{BASE}/office/ppp/analise", json={"periodos": [], "natureza": "nativo"}, headers=S["escritorio"])
        assert r.status_code == 200, r.text
        na = [k for k, v in r.json()["pontos"].items() if v == "nao_aplicavel"]
        assert len(na) == 10, na

    def test_periodo_invalido_422(self):
        r = requests.post(f"{BASE}/office/ppp/analise", json={"periodos": [{"fim": "2001-01-01"}]}, headers=S["escritorio"])
        assert r.status_code == 422


# --- Etapa 15: perfil empresa
class TestEmpresa:
    def test_guia_get(self):
        r = requests.get(f"{BASE}/office/empresa/guia", headers=S["empresa"])
        assert r.status_code == 200, r.text
        telas = r.json()["telas"]
        assert {t["bloco"] for t in telas} == {1, 2, 3, 4, 5, 6}
        assert all("nao_sei" in t["opcoes_extra"] for t in telas)

    def test_guia_post_ordem(self):
        r = requests.post(f"{BASE}/office/empresa/guia", json={"respostas": {}}, headers=S["empresa"])
        assert r.status_code == 200, r.text
        assert r.json()["entrega"]["ordem"] == ["aviso", "botao_download"]
        assert all(i["resposta"] == "nao_sei" and i["situacao"] == "nao_verificavel" for i in r.json()["itens"])

    def test_auditoria_nome_trabalhador_422(self):
        r = requests.post(f"{BASE}/office/empresa/auditoria", json={"estados": {"nome_trabalhador": "x"}}, headers=S["empresa"])
        assert r.status_code == 422

    def test_auditoria_cpf_422(self):
        r = requests.post(f"{BASE}/office/empresa/auditoria", json={"estados": {"EX-01": "529.982.247-25"}}, headers=S["empresa"])
        assert r.status_code == 422

    def test_auditoria_ok(self):
        r = requests.post(f"{BASE}/office/empresa/auditoria", json={"estados": {}}, headers=S["empresa"])
        assert r.status_code == 200, r.text
        assert len(r.json()["estados"]) == 24, r.json()

    def test_consume_beneficio_403(self):
        r = requests.post(f"{BASE}/office/billing/consume", json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "leitura-cnis-ppp"}, headers=S["empresa"])
        assert r.status_code == 403 and r.json()["detail"] == "servico_de_beneficio_do_trabalhador", r.text

    def test_escritorio_comum_403(self):
        r = requests.get(f"{BASE}/office/empresa/guia", headers=S["escritorio"])
        assert r.status_code == 403 and r.json()["detail"] == "so_perfil_empresa"
