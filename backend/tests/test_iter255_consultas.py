# Iter 255: consultas em andamento (arquivos guardados no servidor), isolamento cliente x espaço, página de PDF, tempo especial com slug
import io
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

CRIADAS = []  # consulta_ids criadas aqui (concluídas no fim)


def _pdf(txt="TEST_ CNIS pagina", paginas=2) -> bytes:
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i in range(paginas):
        c.drawString(72, 720, f"{txt} {i + 1} {uuid.uuid4().hex}")
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"owner login {r.status_code}")
    t = r.json()
    return {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}, (t.get('session_token') or t.get('token'))


@pytest.fixture(scope="module")
def cliente():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"cliente login {r.status_code} {r.text[:120]}")
    t = r.json()
    tok = t.get('session_token') or t.get('token')
    return {"Authorization": f"Bearer {tok}"}, tok, t.get("user", {}).get("user_id")


@pytest.fixture(scope="module")
def caso(owner):
    h, _ = owner
    r = requests.get(f"{API}/office/cases", headers=h, timeout=30)
    assert r.status_code == 200
    data = r.json()
    lst = data if isinstance(data, list) else (data.get("items") or data.get("cases") or [])
    if not lst:
        pytest.skip("sem caso no escritório")
    return lst[0]["case_id"]


@pytest.fixture(scope="module", autouse=True)
def limpeza(owner, cliente):
    yield
    h, _ = owner
    hc = cliente[0]
    for cid in CRIADAS:
        r = requests.post(f"{API}/office/consultas/{cid}/concluir", headers=h, timeout=30)
        if r.status_code == 404:
            requests.post(f"{API}/consultas/{cid}/concluir", headers=hc, timeout=30)


class TestConsultasEspaco:
    slug = "leitura-cnis-ppp"

    def test_lista_espaco(self, owner):
        r = requests.get(f"{API}/office/consultas", headers=owner[0], timeout=30)
        assert r.status_code == 200, r.text[:200]
        assert isinstance(r.json(), list)

    def test_upload_guarda_sem_ler_e_fluxo(self, owner, caso):
        h, tok = owner
        pdf = _pdf()
        r = requests.post(f"{API}/office/consultas/servico/{self.slug}/arquivos", headers=h,
                          data={"kind": "cnis", "case_id": caso}, files={"file": ("TEST_cnis.pdf", pdf, "application/pdf")}, timeout=60)
        assert r.status_code == 200, r.text[:300]
        c = r.json()
        CRIADAS.append(c["consulta_id"])
        assert c["slug"] == self.slug and c["case_id"] == caso
        arq = [a for a in c["arquivos"] if a["nome"] == "TEST_cnis.pdf"]
        assert arq and arq[-1]["kind"] == "cnis" and arq[-1]["content_type"] == "application/pdf"
        assert "storage_path" not in arq[-1] and "hash" not in arq[-1]
        assert not c.get("leitura")  # não leu
        aid = arq[-1]["arq_id"]
        # mesmo arquivo não duplica
        r2 = requests.post(f"{API}/office/consultas/servico/{self.slug}/arquivos", headers=h,
                           data={"kind": "cnis", "case_id": caso}, files={"file": ("TEST_cnis.pdf", pdf, "application/pdf")}, timeout=60)
        assert r2.status_code == 200 and len(r2.json()["arquivos"]) == len(c["arquivos"])
        # GET servico com case_id (persistido)
        g = requests.get(f"{API}/office/consultas/servico/{self.slug}", params={"case_id": caso}, headers=h, timeout=30)
        assert g.status_code == 200 and g.json()["consulta_id"] == c["consulta_id"]
        assert any(a["arq_id"] == aid for a in g.json()["arquivos"])
        # sem case_id: outra consulta (ou vazia)
        g0 = requests.get(f"{API}/office/consultas/servico/{self.slug}", headers=h, timeout=30)
        assert g0.status_code == 200 and g0.json().get("consulta_id") != c["consulta_id"]
        # lista do espaço traz com cliente/caso
        li = requests.get(f"{API}/office/consultas", headers=h, timeout=30).json()
        it = next((x for x in li if x["consulta_id"] == c["consulta_id"]), None)
        assert it and it["etapa"] == "Documentos enviados" and it["n_arquivos"] >= 1
        assert "caso" in it and "cliente" in it and "leitura" not in it
        # arquivo bruto
        f = requests.get(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", headers=h, timeout=30)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
        # ?token=
        f2 = requests.get(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", params={"token": tok}, timeout=30)
        assert f2.status_code == 200 and f2.content[:4] == b"%PDF"
        # ?pagina=2 -> PNG
        p = requests.get(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", params={"pagina": 2}, headers=h, timeout=60)
        assert p.status_code == 200, p.text[:200]
        pj = p.json()
        assert pj["imagem"].startswith("data:image/png;base64,") and pj["paginas"] == 2 and pj["pagina"] == 2
        p9 = requests.get(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", params={"pagina": 9}, headers=h, timeout=60)
        assert p9.status_code == 200 and p9.json()["pagina"] == 2
        # arquivo inexistente
        assert requests.get(f"{API}/office/consultas/{c['consulta_id']}/arquivos/ca_nao", headers=h, timeout=30).status_code == 404
        # remover
        d = requests.delete(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", headers=h, timeout=30)
        assert d.status_code == 200 and not any(a["arq_id"] == aid for a in d.json()["arquivos"])
        g2 = requests.get(f"{API}/office/consultas/servico/{self.slug}", params={"case_id": caso}, headers=h, timeout=30).json()
        assert not any(a["arq_id"] == aid for a in g2["arquivos"])

    def test_upload_sem_arquivo_422(self, owner, caso):
        r = requests.post(f"{API}/office/consultas/servico/{self.slug}/arquivos", headers=owner[0], data={"kind": "cnis", "case_id": caso}, timeout=30)
        assert r.status_code == 422

    def test_upload_caso_alheio_404(self, owner):
        r = requests.post(f"{API}/office/consultas/servico/{self.slug}/arquivos", headers=owner[0],
                          data={"kind": "cnis", "case_id": "case_inexistente"}, files={"file": ("a.pdf", _pdf(), "application/pdf")}, timeout=30)
        assert r.status_code in (403, 404)

    def test_te_office_slug_sem_arquivos_usa_guardados(self, owner, caso):
        """Só CNIS guardado -> 422 TE-01 pedindo CTPS e PPP (prova que lê os guardados sem gastar IA)."""
        h, _ = owner
        slug = "relatorio-caso-especial"
        up = requests.post(f"{API}/office/consultas/servico/{slug}/arquivos", headers=h, data={"kind": "cnis", "case_id": caso},
                           files={"file": ("TEST_te_cnis.pdf", _pdf("TEST_ TE"), "application/pdf")}, timeout=60)
        assert up.status_code == 200, up.text[:200]
        CRIADAS.append(up.json()["consulta_id"])
        r = requests.post(f"{API}/office/tempo-especial", headers=h, data={"case_id": caso, "slug": slug}, timeout=60)
        assert r.status_code == 422, r.text[:300]
        txt = str(r.json().get("detail"))
        assert "TE-01" in txt and "CNIS" not in txt.split("Anexe primeiro")[-1].split(".")[0].upper().replace("O LTCAT", ""), txt

    def test_concluir_some_da_lista(self, owner, caso):
        h, _ = owner
        slug = "TEST-servico-iter255"
        up = requests.post(f"{API}/office/consultas/servico/{slug}/arquivos", headers=h, data={"kind": "x"},
                           files={"file": ("TEST_x.pdf", _pdf(), "application/pdf")}, timeout=60)
        assert up.status_code == 200
        cid = up.json()["consulta_id"]
        r = requests.post(f"{API}/office/consultas/{cid}/concluir", headers=h, timeout=30)
        assert r.status_code == 200 and r.json()["ok"] is True
        li = requests.get(f"{API}/office/consultas", headers=h, timeout=30).json()
        assert not any(x["consulta_id"] == cid for x in li)
        g = requests.get(f"{API}/office/consultas/servico/{slug}", headers=h, timeout=30).json()
        assert g == {} or g.get("consulta_id") != cid


class TestConsultasCliente:
    def test_lista_cliente(self, cliente):
        r = requests.get(f"{API}/consultas", headers=cliente[0], timeout=30)
        assert r.status_code == 200 and isinstance(r.json(), list)

    def test_servico_vazio(self, cliente):
        r = requests.get(f"{API}/consultas/servico/TEST-nao-existe", headers=cliente[0], timeout=30)
        assert r.status_code == 200 and r.json() == {}

    def test_cliente_fluxo_e_isolamento(self, cliente, owner, caso):
        hc, tokc, uid = cliente
        h, _ = owner
        # consulta do cliente plantada no banco (sem IA)
        cid = f"cq_TEST{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        db.consultas.insert_one({"consulta_id": cid, "user_id": uid, "office_id": None, "slug": "TEST-cli-iter255", "case_id": None, "status": "em_andamento",
                                 "titulo": "TEST_ consulta", "arquivos": [{"arq_id": "ca_TESTx", "nome": "x.pdf", "kind": "", "content_type": "application/pdf",
                                                                           "storage_path": "nao/existe.pdf", "hash": "x", "tamanho": 1, "em": now}],
                                 "criado_em": now, "atualizado_em": now})
        CRIADAS.append(cid)
        li = requests.get(f"{API}/consultas", headers=hc, timeout=30).json()
        it = next((x for x in li if x["consulta_id"] == cid), None)
        assert it and it["etapa"] == "Documentos enviados" and it["n_arquivos"] == 1
        g = requests.get(f"{API}/consultas/servico/TEST-cli-iter255", headers=hc, timeout=30).json()
        assert g["consulta_id"] == cid and "storage_path" not in g["arquivos"][0]
        # escritório não vê a do cliente
        assert requests.delete(f"{API}/office/consultas/{cid}/arquivos/ca_TESTx", headers=h, timeout=30).status_code == 404
        assert requests.post(f"{API}/office/consultas/{cid}/concluir", headers=h, timeout=30).status_code == 404
        assert requests.get(f"{API}/office/consultas/{cid}/arquivos/ca_TESTx", headers=h, timeout=30).status_code == 404
        # cliente não vê a do escritório
        oli = requests.get(f"{API}/office/consultas", headers=h, timeout=30).json()
        if oli:
            ocid = oli[0]["consulta_id"]
            oarq = (oli[0].get("arquivos") or [{"arq_id": "ca_x"}])[0]["arq_id"]
            assert requests.get(f"{API}/consultas/{ocid}/arquivos/{oarq}", headers=hc, timeout=30).status_code == 404
            assert requests.delete(f"{API}/consultas/{ocid}/arquivos/{oarq}", headers=hc, timeout=30).status_code == 404
            assert requests.post(f"{API}/consultas/{ocid}/concluir", headers=hc, timeout=30).status_code == 404
            assert not any(x["consulta_id"] == ocid for x in requests.get(f"{API}/consultas", headers=hc, timeout=30).json())
        # remover e concluir (cliente)
        d = requests.delete(f"{API}/consultas/{cid}/arquivos/ca_TESTx", headers=hc, timeout=30)
        assert d.status_code == 200 and d.json()["arquivos"] == []
        assert requests.post(f"{API}/consultas/{cid}/concluir", headers=hc, timeout=30).json()["ok"] is True
        assert not any(x["consulta_id"] == cid for x in requests.get(f"{API}/consultas", headers=hc, timeout=30).json())

    def test_sem_token_401(self):
        assert requests.get(f"{API}/consultas", timeout=30).status_code == 401
        assert requests.get(f"{API}/office/consultas", timeout=30).status_code == 401


class TestCruzamentoUnit:
    def test_bloco_cruzamento_e_prompt(self):
        import sys
        sys.path.insert(0, "/app/backend")
        import motores as _mot
        src = open("/app/backend/server.py", encoding="utf-8").read()
        assert "def _bloco_cruzamento" in src
        ns = {}
        ini = src.index("def _bloco_cruzamento")
        fim = src.index("async def _cobrar_leitura_ia")
        exec("from typing import Optional\n" + src[ini:fim], ns)
        b = ns["_bloco_cruzamento"]({"cruzamento": [{"assunto": "Salário 03/2010", "usado": "R$ 3.000 (holerite)", "prova": "holerite", "divergencia": "CNIS R$ 2.000", "motivo": "maior"}],
                                     "comparacao": [{"empresa": "ACME", "inicio": "01/2000", "fim": "12/2005", "situacao": "so_ctps", "observacao": "sem CNIS"},
                                                    {"empresa": "OK", "situacao": "confere"}]})
        assert b["titulo"] == "Cruzamento dos documentos" and len(b["itens"]) == 2
        assert "usado R$ 3.000" in b["itens"][0] and "so ctps" in b["itens"][1]
        assert ns["_bloco_cruzamento"](None) is None
        assert hasattr(_mot, "prompt_leitura")
