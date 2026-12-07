"""Iter182: curadoria (avaliar/corrigir/autorizar atos, teses, fichas, pontos), página /api/conheca (abas por perfil) e NOMES_CLAROS.
ATENÇÃO: preview usa a base real. Aprovar só em 1 ponto, depois recusar; limpeza só pelo código do ponto e marcador TEST_ no parecer."""
import os
import time
import pytest
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
MARCA = "TEST_iter182"
AUT = {"curador": f"{MARCA} Curador", "registro": "OAB/TEST 0000", "parecer": f"{MARCA} parecer de teste automatizado"}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def adm():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def cli():
    return login("teste@inssfacil.com", "teste123")


def P(adm, tipo, codigo, body):
    return requests.post(f"{BASE}/admin/base-curada/propostas/{tipo}/{codigo}", json=body, headers=adm, timeout=90)


# --- Curadoria: listagem ---
class TestListagem:
    def test_sem_auth_e_cliente_bloqueados(self, cli):
        assert requests.get(f"{BASE}/admin/base-curada/propostas", timeout=30).status_code in (401, 403)
        assert requests.get(f"{BASE}/admin/base-curada/propostas", headers=cli, timeout=30).status_code in (401, 403)

    @pytest.mark.parametrize("tipo", ["ato", "tese", "ficha", "ponto"])
    def test_lista_por_tipo_campos(self, adm, tipo):
        r = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": tipo, "so_pendentes": "false"}, headers=adm, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["atos_citaveis"], int) and isinstance(d["teses_citaveis"], int)
        assert d["itens"], f"nenhum item para {tipo}"
        for x in d["itens"]:
            assert x["tipo"] == tipo
            for k in ("codigo", "titulo", "pendente", "atual", "proposta", "estado", "autorizacao", "historico"):
                assert k in x, k
            assert isinstance(x["pendente"], bool) and isinstance(x["historico"], list)
        print(tipo, len(d["itens"]), "itens;", sum(x["pendente"] for x in d["itens"]), "pendentes")

    def test_so_pendentes_e_codigo(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto", "so_pendentes": "true"}, headers=adm, timeout=30)
        assert r.status_code == 200
        it = r.json()["itens"]
        assert all(x["pendente"] or x["estado"] == "rascunho_curador" for x in it)
        if it:
            c = it[0]["codigo"]
            r2 = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto", "codigo": c}, headers=adm, timeout=30)
            assert [x["codigo"] for x in r2.json()["itens"]] == [c]


# --- Curadoria: validações (nada é gravado) ---
class TestValidacoes:
    def test_tipo_invalido_422(self, adm):
        assert P(adm, "xyz", "AT-01", {"acao": "rascunho"}).status_code == 422

    def test_codigo_inexistente_404(self, adm):
        assert P(adm, "ato", "AT-99999", {"acao": "rascunho"}).status_code == 404

    def test_acao_invalida_422(self, adm):
        assert P(adm, "ato", "AT-01", {"acao": "publicar"}).status_code == 422

    @pytest.mark.parametrize("acao", ["aprovar", "recusar"])
    def test_sem_curador_cu04(self, adm, acao):
        r = P(adm, "ato", "AT-01", {"acao": acao, "campos": {}, "autorizacao": {"curador": "ab", "parecer": "parecer longo o bastante"}})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-04"

    def test_parecer_curto_cu04(self, adm):
        r = P(adm, "ato", "AT-01", {"acao": "aprovar", "campos": {}, "autorizacao": {"curador": "Fulano", "parecer": "curto"}})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-04"

    def test_sem_autorizacao_cu04(self, adm):
        r = P(adm, "ato", "AT-01", {"acao": "aprovar", "campos": {}})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-04"

    def test_ato_data_invalida_cu02(self, adm):
        r = P(adm, "ato", "AT-01", {"acao": "aprovar", "campos": {"numero": "1", "data": "01/01/2020", "vigencia_inicio": "2020-01-01", "fonte": "x"}, "autorizacao": AUT})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-02"

    def test_ato_campo_falta_cu01(self, adm):
        r = P(adm, "ato", "AT-01", {"acao": "aprovar", "campos": {"numero": "8.213"}, "autorizacao": AUT})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-01"

    def test_tese_ato_inexistente_cu03(self, adm):
        t = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese"}, headers=adm, timeout=30).json()["itens"][0]
        r = P(adm, "tese", t["codigo"], {"acao": "aprovar", "campos": {"enunciado": "e", "requisitos": "r", "ato_fundamento": "AT-999"}, "autorizacao": AUT})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-03"

    def test_ponto_a_definir_cu01(self, adm):
        p = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto"}, headers=adm, timeout=30).json()["itens"][0]
        r = P(adm, "ponto", p["codigo"], {"acao": "aprovar", "campos": {"responsavel": "A definir"}, "autorizacao": AUT})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-01"


# --- Curadoria: fluxo real num único ponto (rascunho -> aprovar -> recusar) com limpeza por código ---
@pytest.fixture(scope="module")
def ponto(adm):
    it = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto", "so_pendentes": "true"}, headers=adm, timeout=30).json()["itens"]
    livres = [x for x in it if x["estado"] == "pendente" and not DB.base_aprovacoes.find_one({"tipo": "ponto", "codigo": x["codigo"]})]
    if not livres:
        pytest.skip("nenhum ponto pendente sem decisão anterior")
    c = livres[0]["codigo"]
    t0 = datetime.now(timezone.utc)
    yield livres[0]
    DB.base_aprovacoes.delete_one({"tipo": "ponto", "codigo": c})
    n = DB.base_curadoria_log.delete_many({"tipo": "ponto", "codigo": c, "em": {"$gte": t0.replace(tzinfo=None)}}).deleted_count
    print("limpeza: base_curadoria_log removidos", n, "do ponto", c)


class TestFluxoPonto:
    def test_1_rascunho_nao_aplica(self, adm, ponto):
        c = ponto["codigo"]
        r = P(adm, "ponto", c, {"acao": "rascunho", "campos": {"responsavel": f"{MARCA} Resp"}, "autorizacao": {"curador": "", "parecer": ""}})
        assert r.status_code == 200, r.text
        x = r.json()["itens"][0]
        assert x["estado"] == "rascunho_curador"
        assert x["proposta"]["responsavel"] == f"{MARCA} Resp"
        assert x["atual"]["responsavel"] != f"{MARCA} Resp" and x["pendente"] is True
        assert x["historico"] and x["historico"][0]["acao"] == "rascunho"

    def test_2_aprovar_aplica_e_registra(self, adm, ponto):
        c = ponto["codigo"]
        r = P(adm, "ponto", c, {"acao": "aprovar", "campos": {"responsavel": f"{MARCA} Resp"}, "autorizacao": AUT})
        assert r.status_code == 200, r.text
        x = r.json()["itens"][0]
        assert x["estado"] == "aprovada"
        assert x["atual"]["responsavel"] == f"{MARCA} Resp" and x["pendente"] is False
        assert x["autorizacao"]["curador"] == AUT["curador"] and x["autorizacao"]["parecer"] == AUT["parecer"]
        assert x["autorizacao"]["registro"] == AUT["registro"]
        assert x["historico"][0]["acao"] == "aprovar" and x["historico"][0]["autorizacao"]["curador"] == AUT["curador"]
        assert DB.base_curadoria_log.count_documents({"tipo": "ponto", "codigo": c, "acao": "aprovar"}) >= 1
        # GET confirma persistência; some do filtro só pendentes
        g = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto", "codigo": c}, headers=adm, timeout=30).json()["itens"][0]
        assert g["estado"] == "aprovada" and g["atual"]["responsavel"] == f"{MARCA} Resp"
        sp = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "ponto", "so_pendentes": "true"}, headers=adm, timeout=30).json()["itens"]
        assert c not in [y["codigo"] for y in sp]

    def test_3_recusar_retira_aprovacao(self, adm, ponto):
        c = ponto["codigo"]
        r = P(adm, "ponto", c, {"acao": "recusar", "campos": {"responsavel": f"{MARCA} Resp"}, "autorizacao": AUT})
        assert r.status_code == 200, r.text
        x = r.json()["itens"][0]
        assert x["estado"] == "recusada"
        assert x["atual"]["responsavel"] == ponto["atual"]["responsavel"] and x["pendente"] is True
        assert [h["acao"] for h in x["historico"][:3]] == ["recusar", "aprovar", "rascunho"]


# --- Página /api/conheca e NOMES_CLAROS ---
class TestConheca:
    def test_conheca_abas_kpis_temas(self):
        r = requests.get(f"{BASE}/conheca", timeout=30)
        assert r.status_code == 200
        h = r.text
        assert "id='servicos'" in h
        for k in ("consumidor", "escritorio", "contabil", "empresa"):
            assert f"for='pf-{k}'" in h and f"id='perfil-{k}'" in h
        assert h.count("class='kp'") >= 16
        assert "<details class='tema'>" in h and "class='it'" in h
        assert "Mais rendimento e mais qualidade" in h
        assert "{{" not in h, "placeholder do template não substituído"

    def test_conheca_titulo_claro(self):
        h = requests.get(f"{BASE}/conheca", timeout=30).text
        assert "Conferência do eSocial com a folha" in h and "diferenças por trabalhador e mês" in h

    def test_catalogo_app_nomes_claros(self, adm):
        import sys
        sys.path.insert(0, "/app/backend")
        import catalogo
        achou = 0
        for perfil in ("contabil", "escritorio", "empresa"):
            r = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, headers=adm, timeout=30)
            if r.status_code != 200:
                continue
            txt = r.text
            achou += sum(1 for s, n in catalogo.NOMES_CLAROS.items() if n in txt)
        print("nomes claros presentes no /api/catalogo:", achou)
        assert achou > 0
