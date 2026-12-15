"""Iter286: preço único (catálogo/planos), DJEN (rotas, limite, geo-bloqueio), portal do cliente por link, suporte IA com trava, franquia PL-01.
Requer: python ui_setup_iter286.py setup (tokens em /tmp/ui286.json)."""
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE + "/api"
CTX = json.load(open("/tmp/ui286.json"))


def H(kind):
    return {"Authorization": f"Bearer {CTX[kind]['tok']}", "Content-Type": "application/json"}


def cat(perfil):
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Catálogo / preços
@pytest.mark.parametrize("perfil,leituras", [("escritorio", [25, 65, 122]), ("empresa", [7, 19, 36, 75]), ("contabil", [8, 30, 60, 100])])
def test_catalogo_planos(perfil, leituras):
    d = cat(perfil)
    pl = d["planos"]
    precos = [p["tabela_mensal"] for p in pl]
    esperado = [69.9, 149.9, 229.9] + ([399.0] if perfil != "escritorio" else [])
    assert precos == esperado, precos
    assert [p["limite_mes"] for p in pl] == leituras
    for p in pl:
        assert [(x["creditos"], x["valor"]) for x in p["pacotes_uso"]] == [(5, 18.0), (10, 36.0), (20, 72.0)], p["pacotes_uso"]


ETAPAS = {"Entender o caso", "Conferir a prova", "Calcular", "Pedir e recorrer", "Entregar", "Fechar o financeiro"}


@pytest.mark.parametrize("perfil,dest,nao_itens,itens", [
    ("escritorio", {"leitura-cnis", "analise-revisao", "recurso-indeferimento"}, set(), set()),
    ("contabil", {"folha-pagamento", "auditoria-exposicao", "conferencia-enquadramento"}, set(), set()),
    ("empresa", None, {"emissao-nfse", "gestao-caixa"}, {"folha-pagamento"}),
])
def test_catalogo_itens_etapa_destaque(perfil, dest, nao_itens, itens):
    d = cat(perfil)
    slugs = {i["slug"] for i in d["itens"]}
    for i in d["itens"]:
        assert isinstance(i.get("etapa"), int), i["slug"]
        assert i.get("ato") in ETAPAS, (i["slug"], i.get("ato"))
        assert "destaque" in i, i["slug"]
    if dest is not None:
        assert {i["slug"] for i in d["itens"] if i["destaque"]} == dest
    assert not (slugs & nao_itens), slugs & nao_itens
    assert itens <= slugs


def test_catalogo_consumidor_precos():
    d = cat("consumidor")
    assert d["perfil"] == "consumidor" and d["itens"]
    import sys
    sys.path.insert(0, "/app/backend")
    import cobranca as cob
    vals = [round(cob.ILIMITADOS[k]["anual"] / 12 / 0.8, 2) for k in cob.PF_PLANOS]
    assert vals == [49.9, 149.9, 229.9], vals


# ---- DJEN
class TestDjen:
    def test_estado(self):
        r = requests.get(f"{API}/office/djen", headers=H("escritorio"))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["limite"] == 1 and d["plano"] == "basico" and d["ativas"] == 0 and "aviso" in d

    def test_uf_invalida(self):
        r = requests.post(f"{API}/office/djen/oabs", json={"numero": "123456", "uf": "XX"}, headers=H("escritorio"))
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "DJEN-03", r.text

    def test_fluxo_add_limite_coletar_del(self):
        h = H("escritorio")
        r = requests.post(f"{API}/office/djen/oabs", json={"numero": "123.456", "uf": "sp"}, headers=h)
        assert r.status_code == 200 and r.json()["numero"] == "123456" and r.json()["uf"] == "SP", r.text
        r = requests.post(f"{API}/office/djen/oabs", json={"numero": "123456", "uf": "SP"}, headers=h)  # repetida não conta
        assert r.status_code == 200, r.text
        assert requests.get(f"{API}/office/djen", headers=h).json()["ativas"] == 1
        r = requests.post(f"{API}/office/djen/oabs", json={"numero": "654321", "uf": "RJ"}, headers=h)
        assert r.status_code == 402 and r.json()["detail"]["codigo"] == "DJEN-01", r.text
        r = requests.post(f"{API}/office/djen/coletar", headers=h, timeout=120)
        print("coletar:", r.status_code, r.text[:300])
        assert r.status_code == 424 and r.json()["detail"]["codigo"] == "DJEN-02", r.text
        assert requests.get(f"{API}/office/djen", headers=h).json()["ultima_falha"]
        r = requests.get(f"{API}/office/djen/publicacoes", headers=h)
        assert r.status_code == 200 and r.json()["publicacoes"] == []
        r = requests.delete(f"{API}/office/djen/oabs/123456/SP", headers=h)
        assert r.status_code == 200, r.text
        assert requests.get(f"{API}/office/djen", headers=h).json()["ativas"] == 0
        assert requests.delete(f"{API}/office/djen/oabs/999999/SP", headers=h).status_code == 404

    def test_prazo_inexistente(self):
        r = requests.post(f"{API}/office/djen/prazo", json={"publicacao_id": "nao-existe", "vence": "2027-01-15"}, headers=H("escritorio"))
        assert r.status_code == 404, r.text

    def test_sem_auth(self):
        assert requests.get(f"{API}/office/djen").status_code in (401, 403)


# ---- Portal do cliente
@pytest.fixture(scope="module")
def clientes():
    ids = {}
    for k in ("escritorio", "empresa"):
        r = requests.post(f"{API}/office/clients", json={"name": f"TEST_ Portal {k}", "contact": "x"}, headers=H(k))
        assert r.status_code in (200, 201), r.text
        ids[k] = r.json().get("client_id") or r.json().get("client", {}).get("client_id")
    return ids


class TestPortal:
    def test_link_e_dados(self, clientes):
        r = requests.post(f"{API}/office/portal/link/{clientes['escritorio']}", headers=H("escritorio"))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["url"].startswith("/api/portal/") and d["expira_dias"] == 30 and d["cliente"] == "TEST_ Portal escritorio"
        tok = d["url"].rsplit("/", 1)[1]
        j = requests.get(f"{API}/portal/{tok}/dados")
        assert j.status_code == 200, j.text
        jd = j.json()
        assert set(jd) <= {"nome", "status", "etapas", "documentos", "mensagens", "espaco"}, jd.keys()
        assert "prazos" not in jd and jd["nome"] == "TEST_ Portal escritorio" and jd["espaco"].startswith("TEST_")
        hp = requests.get(BASE + d["url"])
        assert hp.status_code == 200 and "text/html" in hp.headers["content-type"]
        assert "TEST_ Portal escritorio" in hp.text and "prazo" not in hp.text.lower().replace("prazos e documentos são tratados", "")
        me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}"})
        assert me.status_code in (401, 403), me.status_code

    def test_outro_espaco_404(self, clientes):
        r = requests.post(f"{API}/office/portal/link/{clientes['empresa']}", headers=H("escritorio"))
        assert r.status_code == 404, r.text

    def test_token_invalido(self):
        assert requests.get(f"{API}/portal/abc.def.ghi/dados").status_code == 403
        assert requests.get(f"{API}/portal/lixo").status_code == 403


# ---- Suporte IA
class TestSuporte:
    def test_escala_caso(self):
        r = requests.post(f"{API}/suporte/ia", json={"pergunta": "qual o prazo do meu recurso?"}, headers=H("escritorio"), timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["escalar"] is True and d["motivo"] == "assunto_de_caso"

    def test_responde_e_decresce(self):
        h = H("empresa")
        r1 = requests.post(f"{API}/suporte/ia", json={"pergunta": "como emito nota fiscal?"}, headers=h, timeout=90)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        print("IA:", d1)
        assert d1["escalar"] is False and len(d1["resposta"]) > 10
        r2 = requests.post(f"{API}/suporte/ia", json={"pergunta": "como emito nota fiscal?"}, headers=h, timeout=90).json()
        assert r2["restantes"] == d1["restantes"] - 1

    def test_validacao(self):
        assert requests.post(f"{API}/suporte/ia", json={"pergunta": "x"}, headers=H("empresa")).status_code == 422
        assert requests.post(f"{API}/suporte/ia", json={"pergunta": "como emito nota?"}).status_code in (401, 403)


# ---- Franquia sem assinatura (não chama ACBr)
def test_nfse_sem_assinatura_pl01():
    st = requests.get(f"{API}/office/nfse/estado", headers=H("empresa"))
    print("nfse estado:", st.status_code, st.text[:200])
    r = requests.post(f"{API}/office/nfse/emitentes", json={"cnpj": "11222333000181", "nome_razao_social": "TEST_ Empresa", "email": "t@exemplo.com", "regime": "simples",
                                                            "logradouro": "Rua X", "numero": "1", "bairro": "Centro", "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"}, headers=H("empresa"))
    print("emitente:", r.status_code, r.text[:300])
    assert r.status_code == 402 and r.json()["detail"]["codigo"] == "PL-01", r.text
