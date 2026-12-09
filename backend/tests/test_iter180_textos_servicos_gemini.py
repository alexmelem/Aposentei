# Iter180: tela de textos dos serviços (rascunho/aprovar/recusar/restaurar), títulos dos perfis profissionais, /conheca e Gemini/imagens
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
AUT = {"curador": "TEST_Responsavel", "registro": "", "parecer": "TEST_ parecer de aprovação automática"}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    return r.json().get("session_token") if r.status_code == 200 else None


@pytest.fixture(scope="module")
def adm():
    t = _login("equipe@inssfacil.com", "EquipeINSS2026")
    if not t:
        pytest.skip("login admin falhou")
    return {"Authorization": f"Bearer {t}"}


def _item(adm, perfil, slug):
    r = requests.get(f"{BASE}/admin/textos-servicos", params={"perfil": perfil}, headers=adm, timeout=30)
    assert r.status_code == 200, r.text
    return next(i for i in r.json()["itens"] if i["slug"] == slug)


def _pub(perfil, slug):
    return next(i for i in requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30).json()["itens"] if i["slug"] == slug)


def _post(adm, perfil, slug, acao, campos=None, aut=None):
    return requests.post(f"{BASE}/admin/textos-servicos/{perfil}/{slug}", json={"acao": acao, "campos": campos or {}, "autorizacao": aut or {}}, headers=adm, timeout=30)


# ---- listagem por perfil + acesso
@pytest.mark.parametrize("perfil,n", [("consumidor", 13), ("escritorio", 21), ("contabil", 22), ("empresa", 8)])
def test_lista_textos_por_perfil(adm, perfil, n):
    r = requests.get(f"{BASE}/admin/textos-servicos", params={"perfil": perfil}, headers=adm, timeout=30)
    assert r.status_code == 200
    j = r.json()
    assert j["perfil"] == perfil and len(j["itens"]) == n and set(j["perfis"]) == {"consumidor", "escritorio", "contabil", "empresa"}
    it = j["itens"][0]
    assert {"slug", "atual", "proposta", "estado", "rascunho_pendente", "rascunho_recusado", "historico", "rotulos"} <= set(it)
    assert set(it["atual"]) >= {"nome", "descricao"}


def test_nao_admin_bloqueado():
    assert requests.get(f"{BASE}/admin/textos-servicos", timeout=30).status_code in (401, 403)
    assert requests.post(f"{BASE}/admin/textos-servicos/consumidor/restituicao-teto", json={"acao": "rascunho"}, timeout=30).status_code in (401, 403)
    t = _login("teste@inssfacil.com", "teste123")
    if t:
        h = {"Authorization": f"Bearer {t}"}
        assert requests.get(f"{BASE}/admin/textos-servicos", headers=h, timeout=30).status_code == 403
        assert requests.get(f"{BASE}/admin/ai/gemini-key", headers=h, timeout=30).status_code == 403


# ---- fluxo completo rascunho -> aprovar -> rascunho -> recusar -> restaurar (sempre restaura)
@pytest.mark.parametrize("perfil,slug", [("escritorio", "guia-contribuicao-atraso"), ("consumidor", "restituicao-teto")])
def test_fluxo_rascunho_aprovar_recusar_restaurar(adm, perfil, slug):
    ini = _item(adm, perfil, slug)
    if ini["estado"] not in ("padrao",) and not ini["estado"] == "recusado":
        pytest.skip(f"{perfil}/{slug} tem texto do usuário ({ini['estado']}); não mexer")
    padrao_nome = _pub(perfil, slug)["nome"]
    novo = {**ini["atual"], "nome": "TEST_Título novo — ganho de teste", "descricao": "TEST_ descrição aprovada pelo teste automático."}
    try:
        # rascunho incompleto é aceito e não publica
        r = _post(adm, perfil, slug, "rascunho", {"nome": "TEST_meio"})
        assert r.status_code == 200, r.text
        it = r.json()["itens"][0]
        assert it["estado"] == "rascunho" and it["rascunho_pendente"] and it["proposta"]["nome"] == "TEST_meio"
        assert _pub(perfil, slug)["nome"] == padrao_nome
        # aprovar: validações
        assert _post(adm, perfil, slug, "aprovar", novo).json()["detail"]["codigo"] == "TX-01"
        assert _post(adm, perfil, slug, "aprovar", novo, {"curador": "AB", "parecer": "TEST_ parecer longo"}).json()["detail"]["codigo"] == "TX-01"
        r = _post(adm, perfil, slug, "aprovar", {**novo, "nome": "TEST_Título sem travessão"}, AUT)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TX-02"
        r = _post(adm, perfil, slug, "aprovar", {**novo, "descricao": "curta"}, AUT)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TX-03"
        # aprovar publica no catálogo e na página web
        r = _post(adm, perfil, slug, "aprovar", novo, AUT)
        assert r.status_code == 200, r.text
        it = r.json()["itens"][0]
        assert it["estado"] == "aprovado" and not it["rascunho_pendente"] and it["autorizacao"]["curador"] == "TEST_Responsavel"
        pub = _pub(perfil, slug)
        assert pub["nome"] == novo["nome"] and pub["descricao"] == novo["descricao"]
        assert "TEST_Título novo" in requests.get(f"{BASE}/conheca", timeout=30).text
        # recusar descarta rascunho e mantém aprovado
        _post(adm, perfil, slug, "rascunho", {**novo, "nome": "TEST_Rascunho recusado — x"})
        r = _post(adm, perfil, slug, "recusar", {}, AUT)
        assert r.status_code == 200, r.text
        it = r.json()["itens"][0]
        assert it["estado"] == "aprovado" and it["rascunho_recusado"] is True and not it["rascunho_pendente"]
        assert _pub(perfil, slug)["nome"] == novo["nome"]
        assert len(it["historico"]) >= 3
    finally:
        r = _post(adm, perfil, slug, "restaurar", {}, AUT)
        assert r.status_code == 200, r.text
    it = r.json()["itens"][0]
    assert it["estado"] == "padrao"
    assert _pub(perfil, slug)["nome"] == padrao_nome
    assert "TEST_Título novo" not in requests.get(f"{BASE}/conheca", timeout=30).text


def test_restaurar_exige_responsavel_e_slug_inexistente(adm):
    assert _post(adm, "consumidor", "restituicao-teto", "restaurar").status_code == 422
    assert _post(adm, "consumidor", "nao-existe", "rascunho").status_code == 404
    assert _post(adm, "consumidor", "restituicao-teto", "apagar").status_code == 422
    assert requests.get(f"{BASE}/admin/textos-servicos", params={"perfil": "xx"}, headers=adm, timeout=30).status_code == 404


# ---- títulos: profissionais sem primeira pessoa; consumidor mantém
def test_titulos_profissionais_sem_primeira_pessoa():
    import re
    for perfil in ("escritorio", "contabil", "empresa"):
        for i in requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30).json()["itens"]:
            assert not re.search(r"\b(meu|minha|meus|minhas|me|eu)\b", i["nome"].lower()), (perfil, i["nome"])
    esc = {i["slug"]: i["nome"] for i in requests.get(f"{BASE}/catalogo", params={"perfil": "escritorio"}, timeout=30).json()["itens"]}
    assert esc["diagnostico-caso"].startswith("Triagem do caso — ")
    con = {i["slug"]: i["nome"] for i in requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()["itens"]}
    assert "meu" in con["diagnostico-caso"].lower()


def test_catalogo_e_conheca():
    j = requests.get(f"{BASE}/catalogo", params={"perfil": "escritorio"}, timeout=30).json()
    assert "faixas_planos" not in j and len(j["itens"]) == 20
    assert len(requests.get(f"{BASE}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["itens"]) == 21
    h = requests.get(f"{BASE}/conheca", timeout=30).text
    for t in ("Com o plano", "Para o seu cliente", "Para o seu escritório"):
        assert t in h
    assert "sem contar" not in h and "13 hipóteses" not in h


# ---- Gemini
def test_gemini_key_status(adm):
    r = requests.get(f"{BASE}/admin/ai/gemini-key", headers=adm, timeout=30)
    assert r.status_code == 200
    j = r.json()
    assert isinstance(j["ativo"], bool) and set(j["modelos"]) == {"simples", "dificil", "imagem"}
    assert "flash" in j["modelos"]["simples"].lower() and "pro" in j["modelos"]["dificil"].lower()
    assert "ct" not in j and "nonce" not in j


def test_gemini_ativo_sem_chave_404(adm):
    if requests.get(f"{BASE}/admin/ai/gemini-key", headers=adm, timeout=30).json()["configured"]:
        pytest.skip("chave própria salva")
    r = requests.put(f"{BASE}/admin/ai/gemini-ativo", json={"ativo": False}, headers=adm, timeout=30)
    assert r.status_code == 404 and r.json()["detail"] == "gemini_nao_conectado"


def test_gemini_key_invalida_400(adm):
    r = requests.put(f"{BASE}/admin/ai/gemini-key", json={"api_key": "TEST_chave_invalida_1234567890"}, headers=adm, timeout=60)
    assert r.status_code == 400 and "chave_invalida" in r.text


def test_imagem_ia_lista_e_arquivo(adm):
    lst = requests.get(f"{BASE}/admin/ai/imagens", headers=adm, timeout=30).json()
    if not lst:  # gera no máximo 1 imagem
        r = requests.post(f"{BASE}/admin/ai/imagens", json={"prompt": "TEST_ aposentado sorrindo em uma praça ensolarada, ilustração"}, headers=adm, timeout=180)
        assert r.status_code == 200, r.text
        assert r.json()["origem"] == "plataforma"
        lst = requests.get(f"{BASE}/admin/ai/imagens", headers=adm, timeout=30).json()
    assert lst and "_id" not in lst[0] and lst[0]["imagem_id"].startswith("img_") and lst[0]["origem"] in ("plataforma", "gemini_proprio")
    tok = adm["Authorization"].split()[1]
    f = requests.get(f"{BASE}/admin/ai/imagens/{lst[0]['imagem_id']}", params={"token": tok}, timeout=60)
    assert f.status_code == 200 and f.headers["content-type"].startswith("image/") and len(f.content) > 1000
    assert requests.get(f"{BASE}/admin/ai/imagens/img_naoexiste", headers=adm, timeout=30).status_code == 404


def test_chat_ai_ask_responde():
    t = _login("teste@inssfacil.com", "teste123")
    if not t:
        pytest.skip("login cliente falhou")
    r = requests.post(f"{BASE}/ai/ask", json={"question": "O que é o CNIS? Responda em uma frase."}, headers={"Authorization": f"Bearer {t}"}, timeout=120)
    assert r.status_code == 200, r.text[:300]
    assert r.headers["content-type"].startswith("text/event-stream")  # resposta em streaming (SSE)
    txt = "".join(l[5:] for l in r.text.splitlines() if l.startswith("data:"))
    assert "CNIS" in txt and len(txt) > 20, txt[:200]
