"""Iter231: serviços dos outros perfis (catalogo?perfil + /me/perfil-inicial) e curadoria: incluir tese/norma (novo + anexo com IA).
Limpeza: itens criados são apagados de db.base_itens_novos/base_aprovacoes pelo código retornado; perfil_inicial é restaurado."""
import io
import os
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CRIADOS = []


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
    u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "perfil_inicial": 1})
    h = login("teste@inssfacil.com", "teste123")
    yield h
    DB.users.update_one({"email": "teste@inssfacil.com"}, {"$set": {"perfil_inicial": (u or {}).get("perfil_inicial")}})


@pytest.fixture(scope="module")
def owner():
    u = DB.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "perfil_inicial": 1})
    h = login("test_owner_desat@exemplo.com", "Teste123!")
    yield h
    DB.users.update_one({"email": "test_owner_desat@exemplo.com"}, {"$set": {"perfil_inicial": (u or {}).get("perfil_inicial")}})


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for tipo, cod in CRIADOS:
        DB.base_itens_novos.delete_one({"tipo": tipo, "codigo": cod})
        DB.base_aprovacoes.delete_one({"tipo": tipo, "codigo": cod})


def _pdf_decisao():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    linhas = ["SUPERIOR TRIBUNAL DE JUSTIÇA - TEMA REPETITIVO 1031", "Processo: REsp 1.831.371/SP. Relator: Min. Napoleão Nunes Maia Filho. Julgado em 2020-12-09.",
              "Tese firmada: É admissível o reconhecimento da atividade especial de vigilante, com ou sem o uso de arma de fogo,",
              "em data posterior à Lei 9.032/1995 e ao Decreto 2.172/1997, desde que haja a comprovação da efetiva nocividade",
              "da atividade, por qualquer meio de prova até 5.3.1997, momento em que se passa a exigir apresentação de laudo",
              "técnico ou elemento material equivalente, para comprovar a permanente, não ocasional nem intermitente, exposição",
              "à atividade nociva, que coloque em risco a integridade física do segurado. Fundamento: Lei 8.213/1991, art. 57 e 58.",
              "A decisão não afirma que todo vigilante tem direito automático ao tempo especial sem prova da nocividade."]
    y = 800
    for ln in linhas:
        c.drawString(30, y, ln[:110])
        y -= 18
    c.save()
    return buf.getvalue()


# --- Outros perfis: catálogo por perfil ---
class TestCatalogoPerfis:
    @pytest.mark.parametrize("perfil", ["consumidor", "escritorio", "contabil", "empresa"])
    def test_catalogo_perfil(self, cli, perfil):
        r = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, headers=cli, timeout=30)
        assert r.status_code == 200, r.text[:200]
        itens = r.json().get("itens") or []
        assert any(i.get("slug") for i in itens), f"sem itens com slug para {perfil}"


# --- Outros perfis: Usar (troca de perfil) ---
class TestUsarPerfil:
    def test_consumidor_para_contabil_sem_espaco(self, cli):
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=cli, timeout=30)
        assert r.status_code == 200 and r.json()["perfil"] == "contabil"
        assert DB.users.find_one({"email": "teste@inssfacil.com"})["perfil_inicial"] == "contabil"

    def test_owner_escritorio_tem_espaco(self, owner):
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=owner, timeout=30)
        assert r.status_code == 200 and r.json().get("espaco"), r.text

    def test_owner_para_consumidor(self, owner):
        r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=owner, timeout=30)
        assert r.status_code == 200 and r.json().get("espaco") is None

    def test_perfil_invalido(self, cli):
        assert requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "membro"}, headers=cli, timeout=30).status_code == 422


# --- Curadoria: incluir item novo ---
class TestCuradoriaNovo:
    def test_sem_admin_bloqueado(self, cli):
        assert requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "tese", "titulo": "TEST_x"}, headers=cli, timeout=30).status_code in (401, 403)
        assert requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "tese", "titulo": "TEST_x"}, timeout=30).status_code in (401, 403)

    def test_validacao(self, adm):
        assert requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "ficha", "titulo": "TEST_x"}, headers=adm, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "tese", "titulo": "ab"}, headers=adm, timeout=30).status_code == 422

    def test_criar_tese_e_listar(self, adm):
        body = {"tipo": "tese", "titulo": "TEST_iter231 tese vigilante", "campos": {"enunciado": "TEST enunciado", "requisitos": "TEST req", "nao_afirma": "TEST lim", "ato_fundamento": "AT-01", "orgao": "STJ", "numero_decisao": "Tema 1031"}}
        r = requests.post(f"{BASE}/admin/base-curada/novo", json=body, headers=adm, timeout=30)
        assert r.status_code == 200, r.text
        cod = r.json()["codigo"]
        CRIADOS.append(("tese", cod))
        assert cod.startswith("TS-")
        l = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese", "codigo": cod}, headers=adm, timeout=30).json()
        it = [x for x in l["itens"] if x["codigo"] == cod]
        assert it and it[0]["estado"] == "rascunho_curador" and it[0]["proposta"]["enunciado"] == "TEST enunciado"
        lp = requests.get(f"{BASE}/admin/base-curada/propostas", params={"tipo": "tese", "so_pendentes": "true"}, headers=adm, timeout=30).json()
        assert any(x["codigo"] == cod for x in lp["itens"]), "novo item não aparece em 'Só pendentes'"

    def test_criar_ato_codigo_sequencial(self, adm):
        r1 = requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "ato", "titulo": "TEST_iter231 ato A", "campos": {"numero": "1", "data": "2020-01-01"}}, headers=adm, timeout=30)
        r2 = requests.post(f"{BASE}/admin/base-curada/novo", json={"tipo": "ato", "titulo": "TEST_iter231 ato B", "campos": {}}, headers=adm, timeout=30)
        assert r1.status_code == 200 and r2.status_code == 200
        c1, c2 = r1.json()["codigo"], r2.json()["codigo"]
        CRIADOS.extend([("ato", c1), ("ato", c2)])
        assert c1.startswith("AT-") and int(c2.split("-")[1]) == int(c1.split("-")[1]) + 1
        assert DB.base_itens_novos.count_documents({"codigo": {"$in": [c1, c2]}}) == 2


# --- Curadoria: leitura do anexo com IA ---
class TestCuradoriaAnexo:
    def test_anexo_pdf_tese(self, adm):
        r = requests.post(f"{BASE}/admin/base-curada/anexo", headers=adm, data={"tipo": "tese"},
                          files={"file": ("decisao.pdf", _pdf_decisao(), "application/pdf")}, timeout=180)
        assert r.status_code == 200, r.text[:300]
        c = r.json()["campos"]
        assert c.get("titulo") and c.get("enunciado"), c
        assert "vigilante" in (c.get("enunciado", "") + c.get("titulo", "")).lower()
        print("CAMPOS ANEXO:", c)

    def test_anexo_invalido(self, adm):
        r = requests.post(f"{BASE}/admin/base-curada/anexo", headers=adm, data={"tipo": "tese"},
                          files={"file": ("x.txt", b"lixo", "text/plain")}, timeout=120)
        assert r.status_code == 422

    def test_anexo_tipo_invalido(self, adm):
        r = requests.post(f"{BASE}/admin/base-curada/anexo", headers=adm, data={"tipo": "ficha"}, files={"file": ("x.pdf", b"%PDF", "application/pdf")}, timeout=60)
        assert r.status_code == 422

    def test_anexo_sem_admin(self, cli):
        r = requests.post(f"{BASE}/admin/base-curada/anexo", headers=cli, data={"tipo": "tese"}, files={"file": ("x.pdf", b"%PDF", "application/pdf")}, timeout=60)
        assert r.status_code in (401, 403)
