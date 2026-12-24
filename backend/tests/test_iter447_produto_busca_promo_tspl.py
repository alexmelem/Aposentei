# iter447: Estoque (empresa) - busca do produto pelo código (estoque/cache/OFF/GTIN), preço de oferta, etiquetas promo (PDF) e TSPL (Bluetooth)
# Rode serial: pytest -n 0 (troca o espaço ativo do usuário demo no teste de 403)
import io
import os
import uuid
from datetime import date, timedelta
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
EMP = "of_demo_empresa"
HOJE = date.today()


def dv(d12):
    s = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(d12))
    return str((10 - s % 10) % 10)


def _db():
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="class")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    tok = r.json().get("session_token") or r.json().get("token")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    assert s.post(f"{API}/espacos/ativo", json={"office_id": EMP}).status_code == 200
    created = []
    yield {"s": s, "created": created}
    db = _db()
    for iid in created:  # limpeza só pelos ids criados
        db.gestao_estoque.delete_one({"item_id": iid, "office_id": EMP, "nome": {"$regex": "^TEST_"}})
        db.gestao_mov.delete_many({"item_id": iid, "office_id": EMP})
    s.post(f"{API}/espacos/ativo", json={"office_id": EMP})


def _novo(ctx, **kw):
    body = {"nome": f"TEST_prod_{uuid.uuid4().hex[:5]}", "preco": 10.0, **kw}
    r = ctx["s"].post(f"{API}/office/gestao/estoque", json=body)
    if r.status_code == 200:
        ctx["created"].append(r.json()["item_id"])
    return r


def _pdf_txt(content):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)


class TestProdutoBuscaPromoTspl:
    # --- produto-busca ---
    def test_busca_codigo_invalido_422(self, ctx):
        for c in ("123", "abc12345", "123456789012345"):
            assert ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": c}).status_code == 422

    def test_busca_ja_cadastrado(self, ctx):
        r = _novo(ctx)
        assert r.status_code == 200, r.text
        cod = r.json()["codigo_barras"]
        b = ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": cod})
        assert b.status_code == 200, b.text
        j = b.json()
        assert j["encontrado"] is True and j["ja_cadastrado"] is True and j["item_id"] == r.json()["item_id"] and j["fonte"] == "Seu estoque"

    def test_busca_open_food_facts_coca(self, ctx):
        b = ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": "7894900011517"}, timeout=30)
        assert b.status_code == 200, b.text
        j = b.json()
        assert j["encontrado"] is True and "coca" in j["nome"].lower() and j["fonte"] == "Open Food Facts", j
        assert _db().produtos_gtin.find_one({"codigo": "7894900011517"})

    def test_busca_gtin_moca_e_cache(self, ctx):
        b = ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": "7891000100103"}, timeout=40)
        assert b.status_code == 200, b.text
        j = b.json()
        assert j["encontrado"] is True, j
        assert "MOCA" in j["nome"].upper() or "MOÇA" in j["nome"].upper(), j
        # iter447: o Open Food Facts passou a ter esse código (sem NCM); GTIN só entra se o OFF não achar
        assert j["fonte"] in ("GTIN", "Open Food Facts"), j
        if j["fonte"] == "GTIN":
            assert j["ncm"] == "04029900", j
        c = _db().produtos_gtin.find_one({"codigo": "7891000100103"}, {"_id": 0})
        assert c and c["fonte"] == j["fonte"]
        # 2a chamada vem do cache (mesma resposta)
        b2 = ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": "7891000100103"}, timeout=20).json()
        assert b2["nome"] == j["nome"] and b2["fonte"] == j["fonte"]

    def test_busca_nao_encontrado(self, ctx):
        d12 = "789999000" + "042"  # código com dígito verificador válido e inexistente (1 chamada GTIN)
        b = ctx["s"].get(f"{API}/office/gestao/produto-busca", params={"codigo": d12 + dv(d12)}, timeout=40)
        assert b.status_code == 200, b.text
        assert b.json() == {"encontrado": False}

    # --- preco_promo / promo_ate ---
    def test_post_promo_persiste(self, ctx):
        ate = (HOJE + timedelta(days=10)).isoformat()
        r = _novo(ctx, preco=20.0, preco_promo=15.9, promo_ate=ate)
        assert r.status_code == 200, r.text
        it = next(i for i in ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"] if i["item_id"] == r.json()["item_id"])
        assert it["preco_promo"] == 15.9 and it["promo_ate"] == ate

    def test_post_promo_formato_ruim_422(self, ctx):
        for bad in ("31/12/2026", "2026-1-1", "amanha"):
            assert _novo(ctx, promo_ate=bad).status_code == 422
        assert _novo(ctx, preco_promo=-1).status_code == 422

    def test_patch_promo_e_limpa(self, ctx):
        iid = _novo(ctx).json()["item_id"]
        ate = (HOJE + timedelta(days=5)).isoformat()
        assert ctx["s"].patch(f"{API}/office/gestao/estoque/{iid}", json={"preco_promo": 7.5, "promo_ate": ate}).status_code == 200
        it = next(i for i in ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"] if i["item_id"] == iid)
        assert it["preco_promo"] == 7.5 and it["promo_ate"] == ate
        assert ctx["s"].patch(f"{API}/office/gestao/estoque/{iid}", json={"promo_ate": "05/01/2027"}).status_code == 422
        assert ctx["s"].patch(f"{API}/office/gestao/estoque/{iid}", json={"preco_promo": 0, "promo_ate": ""}).status_code == 200
        it = next(i for i in ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"] if i["item_id"] == iid)
        assert it["preco_promo"] == 0 and it["promo_ate"] == ""

    # --- etiquetas.pdf promo ---
    def test_pdf_promo_valida_vencida_sem(self, ctx):
        ok = _novo(ctx, preco=20.0, preco_promo=15.9, promo_ate=(HOJE + timedelta(days=3)).isoformat()).json()["item_id"]
        venc = _novo(ctx, preco=30.0, preco_promo=25.0, promo_ate=(HOJE - timedelta(days=1)).isoformat()).json()["item_id"]
        sem = _novo(ctx, preco=40.0).json()["item_id"]
        txt = {}
        for k, iid in (("ok", ok), ("venc", venc), ("sem", sem)):
            r = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": iid, "promo": "true"})
            assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200]
            txt[k] = _pdf_txt(r.content)
        assert "DE R$ 20,00" in txt["ok"] and "POR R$ 15,90" in txt["ok"] and "Oferta válida até" in txt["ok"], txt["ok"]
        assert "POR" not in txt["venc"] and "R$ 30,00" in txt["venc"], txt["venc"]
        assert "POR" not in txt["sem"] and "R$ 40,00" in txt["sem"], txt["sem"]

    # --- etiquetas.tspl ---
    def test_tspl_blocos_ean13_promo_ascii(self, ctx):
        a = _novo(ctx, nome="TEST_Pão de Açúcar \"Fino\"", preco=8.0)
        b = _novo(ctx, preco=20.0, preco_promo=15.9, promo_ate=(HOJE + timedelta(days=3)).isoformat())
        c = _novo(ctx, codigo_barras=f"TEST-{uuid.uuid4().hex[:6]}", preco=5.0)
        ids = [a.json()["item_id"], b.json()["item_id"], c.json()["item_id"]]
        r = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": ",".join(ids), "qtd": 150, "tam": "40x25", "promo": "true"})
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith("text/plain")
        t = r.text
        assert all(ord(ch) < 128 for ch in t), "TSPL com caracteres não ASCII"
        assert t.count("SIZE 40 mm,25 mm") == 3 and t.count("GAP 2 mm,0 mm") == 3 and t.count("CLS") == 3
        assert t.count("PRINT 1,100") == 3
        assert "Pao de Acucar" in t
        ean = a.json()["codigo_barras"]
        assert f'"EAN13",' in t and f'"{ean[:-1]}"' in t and f'"{ean}"' not in t
        assert '"128",' in t and c.json()["codigo_barras"] in t
        assert "POR R$ 15,90" in t and "DE R$ 20,00" in t and "OFERTA ATE" in t

    def test_tspl_sem_promo_e_sem_preco(self, ctx):
        iid = _novo(ctx, preco=20.0, preco_promo=15.9, promo_ate=(HOJE + timedelta(days=3)).isoformat()).json()["item_id"]
        t = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": iid, "qtd": 2}).text
        assert "POR" not in t and "R$ 20,00" in t and "PRINT 1,2" in t
        t2 = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": iid, "preco": "false"}).text
        assert "R$" not in t2 and "PRINT 1,1" in t2

    def test_tspl_ids_inexistentes_404(self, ctx):
        assert ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": "it_nao_existe"}).status_code == 404

    def test_sem_auth_401(self):
        assert requests.get(f"{API}/office/gestao/produto-busca", params={"codigo": "7894900011517"}).status_code in (401, 403)
        assert requests.get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": "x"}).status_code in (401, 403)

    # --- espaço não-empresa: 403 (por último na classe; volta ao empresa) ---
    def test_zz_espaco_nao_empresa_403(self, ctx):
        s = ctx["s"]
        assert s.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}).status_code == 200
        try:
            assert s.get(f"{API}/office/gestao/produto-busca", params={"codigo": "7894900011517"}).status_code == 403
            assert s.get(f"{API}/office/gestao/estoque/etiquetas.tspl", params={"ids": "x"}).status_code == 403
        finally:
            assert s.post(f"{API}/espacos/ativo", json={"office_id": EMP}).status_code == 200
