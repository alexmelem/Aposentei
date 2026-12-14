# Iter271: leitura em segundo plano (analyze-fundo + /leitura + aviso), relatório da simulação em PDF estruturado e cache de 5 min dos PDFs.
import io
import os
import time

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
EMAIL, SENHA = "teste@inssfacil.com", "teste123"


@pytest.fixture(scope="module")
def tok():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": SENHA}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    d = r.json()
    return d.get("session_token") or d.get("token")


@pytest.fixture(scope="module")
def H(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---- Leitura em segundo plano ----
class TestLeituraFundo:
    doc_id = None

    def test_upload_e_analyze_fundo_responde_na_hora(self, H):
        with open("/tmp/cnis.pdf", "rb") as f:
            r = requests.post(f"{BASE_URL}/api/upload", headers=H, files={"file": ("TEST_cnis.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=60)
        assert r.status_code == 200, r.text
        TestLeituraFundo.doc_id = r.json()["doc_id"]
        t0 = time.time()
        r = requests.post(f"{BASE_URL}/api/documents/{self.doc_id}/analyze-fundo", headers=H, timeout=30)
        dt = time.time() - t0
        assert r.status_code == 200, r.text
        assert r.json() == {"status": "lendo"}
        assert dt < 3, f"analyze-fundo demorou {dt:.1f}s"

    def test_leitura_status_imediato_lendo(self, H):
        r = requests.get(f"{BASE_URL}/api/documents/{self.doc_id}/leitura", headers=H, timeout=30)
        assert r.status_code == 200
        assert r.json()["status"] in ("lendo", "pronto")  # CNIS digital pode terminar em <1 s

    def test_leitura_termina_pronto(self, H):
        st = None
        for _ in range(30):
            time.sleep(3)
            st = requests.get(f"{BASE_URL}/api/documents/{self.doc_id}/leitura", headers=H, timeout=30).json()
            if st["status"] != "lendo":
                break
        print("leitura:", st)
        assert st["status"] == "pronto", st
        assert st.get("nome")

    def test_notificacao_criada(self, H):
        r = requests.get(f"{BASE_URL}/api/notifications", headers=H, timeout=30)
        assert r.status_code == 200
        d = r.json()
        itens = d if isinstance(d, list) else (d.get("items") or d.get("notifications") or d.get("itens") or [])
        hits = [n for n in itens if str(n.get("title", "")).startswith(("Leitura pronta", "Não deu para ler"))]
        assert hits, f"sem notificação; primeiras: {[n.get('title') for n in itens[:5]]}"
        n = hits[0]
        assert (n.get("url") or n.get("link") or n.get("action_url")) == "/documentos", n

    def test_analyze_fundo_doc_inexistente_404(self, H):
        r = requests.post(f"{BASE_URL}/api/documents/doc_naoexiste123/analyze-fundo", headers=H, timeout=30)
        assert r.status_code == 404

    def test_analyze_fundo_sem_auth_401(self):
        r = requests.post(f"{BASE_URL}/api/documents/{self.doc_id}/analyze-fundo", timeout=30)
        assert r.status_code == 401

    def test_cleanup_doc(self, H):
        r = requests.delete(f"{BASE_URL}/api/documents/{self.doc_id}", headers=H, timeout=30)
        assert r.status_code in (200, 204)


# ---- Relatório da simulação (PDF estruturado) + cache ----
class TestRelatorioSimulacao:
    rel_id = None

    def test_simulacao_e_relatorio(self, H):
        ult = requests.get(f"{BASE_URL}/api/simulacao/consumidor/ultima", headers=H, timeout=30).json()
        entrada = ult.get("entrada") or {"sexo": "F", "nascimento": "1966-05-10", "tc_anos": 28, "tc_meses": 3, "tc_ec_anos": 22, "tc_ec_meses": 0, "continua": True, "media_centavos": 350000}
        r = requests.post(f"{BASE_URL}/api/simulacao/consumidor", headers=H, json=entrada, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json().get("regras")
        r = requests.post(f"{BASE_URL}/api/relatorio", headers=H, json={"titulo": "TEST_Simulação do benefício", "servico": "simulacao", "linhas": ["Resumo: teste"]}, timeout=30)
        assert r.status_code == 200, r.text
        TestRelatorioSimulacao.rel_id = r.json()["rel_id"]

    def test_pdf_estruturado_e_cache(self, tok):
        url = f"{BASE_URL}/api/relatorio/{self.rel_id}/pdf?token={tok}&p={int(time.time() * 1000)}"
        t0 = time.time()
        r1 = requests.get(url, timeout=120)
        d1 = time.time() - t0
        assert r1.status_code == 200 and r1.headers["content-type"].startswith("application/pdf")
        assert r1.content[:4] == b"%PDF"
        t0 = time.time()
        r2 = requests.get(url, timeout=120)
        d2 = time.time() - t0
        print(f"1ª {d1:.2f}s 2ª {d2:.2f}s tamanho {len(r1.content)}")
        assert r2.content == r1.content
        from pypdf import PdfReader
        pdf = PdfReader(io.BytesIO(r1.content))
        txt = "\n".join(p.extract_text() or "" for p in pdf.pages)
        open("/tmp/iter271_sim.txt", "w").write(txt)
        print("paginas:", len(pdf.pages))
        assert len(pdf.pages) <= 6
        low = txt.lower()
        assert "regra" in low
        assert ("cumpr" in low or "falta" in low)

    def test_cache_nao_libera_sem_autenticacao(self, H):
        # PDF pedido com cabeçalho Authorization (sem token na URL) fica no cache: o mesmo endereço sem login não pode devolver o PDF
        url = f"{BASE_URL}/api/relatorio/{self.rel_id}/pdf?p=sec{int(time.time())}"
        r1 = requests.get(url, headers=H, timeout=120)
        assert r1.status_code == 200
        r2 = requests.get(url, timeout=60)
        assert r2.status_code == 401, f"cache devolveu {r2.status_code} {r2.headers.get('content-type')} sem autenticação"

    def test_pdf_outro_rel_404(self, tok):
        r = requests.get(f"{BASE_URL}/api/relatorio/rel_naoexiste/pdf?token={tok}", timeout=60)
        assert r.status_code == 404
