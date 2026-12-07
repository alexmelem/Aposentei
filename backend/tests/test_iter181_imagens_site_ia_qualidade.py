# Iter181: imagens IA publicadas no site/perfis + registro "qual IA escreveu" (qualidade da IA)
import os
import time
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
IMG = "img_2dc23f3b24c1"
LOCAIS = ["hero", "consumidor", "escritorio", "contabil", "empresa"]


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    tok = r.json().get("session_token") or r.json().get("token")
    s.headers.update({"Authorization": f"Bearer {tok}"})
    # estado original para restaurar
    orig = s.get(f"{BASE_URL}/api/admin/ai/imagens-site", timeout=30).json().get("locais", {})
    yield s
    # retira tudo que este teste publicou e restaura o que havia antes
    for k in LOCAIS:
        s.post(f"{BASE_URL}/api/admin/ai/imagens/{IMG}/usar", json={"local": k, "usar": False}, timeout=30)
    for k, v in orig.items():
        s.post(f"{BASE_URL}/api/admin/ai/imagens/{v}/usar", json={"local": k, "usar": True}, timeout=30)


# --- Imagens: auth / validação
class TestImagensValidacao:
    def test_usar_sem_auth_401(self):
        r = requests.post(f"{BASE_URL}/api/admin/ai/imagens/{IMG}/usar", json={"local": "hero", "usar": True}, timeout=30)
        assert r.status_code in (401, 403)

    def test_imagens_site_admin_sem_auth(self):
        assert requests.get(f"{BASE_URL}/api/admin/ai/imagens-site", timeout=30).status_code in (401, 403)

    def test_usar_id_inexistente_404(self, admin):
        r = admin.post(f"{BASE_URL}/api/admin/ai/imagens/img_naoexiste000/usar", json={"local": "hero", "usar": True}, timeout=30)
        assert r.status_code == 404

    def test_usar_local_invalido_422(self, admin):
        r = admin.post(f"{BASE_URL}/api/admin/ai/imagens/{IMG}/usar", json={"local": "rodape", "usar": True}, timeout=30)
        assert r.status_code == 422

    def test_imagem_existe(self, admin):
        ids = [x["imagem_id"] for x in admin.get(f"{BASE_URL}/api/admin/ai/imagens", timeout=30).json()]
        assert IMG in ids


# --- Imagens: publicar -> público/site -> retirar
class TestImagensFluxo:
    def test_publicar_todos_e_publico(self, admin):
        for k in LOCAIS:
            r = admin.post(f"{BASE_URL}/api/admin/ai/imagens/{IMG}/usar", json={"local": k, "usar": True}, timeout=30)
            assert r.status_code == 200, r.text
            assert r.json()["locais"][k] == IMG
        g = admin.get(f"{BASE_URL}/api/admin/ai/imagens-site", timeout=30).json()
        assert all(g["locais"].get(k) == IMG for k in LOCAIS)
        assert set(g["nomes"].keys()) == set(LOCAIS)
        pub = requests.get(f"{BASE_URL}/api/site/imagens", timeout=30).json()
        for k in LOCAIS:
            assert pub[k].startswith(f"/api/site/imagem/{k}?v=")

    def test_site_imagem_binario(self, admin):
        r = requests.get(f"{BASE_URL}/api/site/imagem/hero", timeout=60)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/")
        assert len(r.content) > 1000
        # cache-control é sobrescrito pelo ingress do preview (no-store); o app envia public, max-age=3600

    def test_conheca_hero_e_pimg(self, admin):
        html = requests.get(f"{BASE_URL}/api/conheca", timeout=60).text
        assert "/api/site/imagem/hero" in html
        assert "background-image" in html
        assert html.count("class='pimg'") >= 4, html.count("class='pimg'")

    def test_retirar_todos(self, admin):
        for k in LOCAIS:
            r = admin.post(f"{BASE_URL}/api/admin/ai/imagens/{IMG}/usar", json={"local": k, "usar": False}, timeout=30)
            assert r.status_code == 200
            assert k not in r.json()["locais"]
        assert requests.get(f"{BASE_URL}/api/site/imagens", timeout=30).json() == {}
        assert requests.get(f"{BASE_URL}/api/site/imagem/hero", timeout=30).status_code == 404
        html = requests.get(f"{BASE_URL}/api/conheca", timeout=60).text
        assert "/api/site/imagem/hero" not in html and "class='pimg'" not in html

    def test_site_imagem_local_desconhecido_404(self):
        assert requests.get(f"{BASE_URL}/api/site/imagem/xpto", timeout=30).status_code == 404


# --- Registro da IA / qualidade
class TestQualidadeIA:
    def test_sem_auth(self):
        assert requests.get(f"{BASE_URL}/api/admin/ia/qualidade", timeout=30).status_code in (401, 403)

    @pytest.mark.parametrize("dias", [7, 30, 90])
    def test_estrutura(self, admin, dias):
        r = admin.get(f"{BASE_URL}/api/admin/ia/qualidade?dias={dias}", timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert d["dias"] == dias
        assert isinstance(d["por_modelo"], list) and isinstance(d["por_finalidade"], list) and isinstance(d["documentos"], list)
        for m in d["por_modelo"]:
            assert {"nome", "modelo", "chave", "usos", "reserva", "ms_medio"} <= set(m)
        for x in d["documentos"]:
            assert x["tipo"] in ("Peça", "Relatório", "Documento") and isinstance(x["ia"], str)

    def test_chamada_llm_registrada(self, admin):
        antes = admin.get(f"{BASE_URL}/api/admin/ia/qualidade?dias=7", timeout=60).json()
        n0 = sum(m["usos"] for m in antes["por_modelo"])
        
        # chat de suporte: dispara _llm_send
        r = admin.post(f"{BASE_URL}/api/support/chat", json={"text": "TEST_ Como vejo meu extrato?"}, timeout=120)
        if r.status_code == 404:
            pytest.skip("rota de chat de suporte diferente")
        assert r.status_code == 200, r.text[:300]
        time.sleep(2)
        depois = admin.get(f"{BASE_URL}/api/admin/ia/qualidade?dias=7", timeout=60).json()
        assert sum(m["usos"] for m in depois["por_modelo"]) > n0
