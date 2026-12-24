# iter446: Estoque (empresa) - geração de código EAN-13/SKU, gerar-codigo e etiquetas.pdf
import os
import re
import uuid
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
EMP = "of_demo_empresa"


def ean_ok(c):
    if not (c.isdigit() and len(c) == 13):
        return False
    s = sum(int(x) * (3 if i % 2 else 1) for i, x in enumerate(c[:12]))
    return str((10 - s % 10) % 10) == c[12]


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code} {r.text[:200]}")
    tok = r.json().get("session_token") or r.json().get("token")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    a = s.post(f"{API}/espacos/ativo", json={"office_id": EMP})
    assert a.status_code == 200, a.text
    created = []
    yield {"s": s, "tok": tok, "created": created}
    for iid in created:  # limpeza só pelos ids criados
        from pymongo import MongoClient
        load_dotenv('/app/backend/.env')
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        db.gestao_estoque.delete_one({"item_id": iid, "office_id": EMP, "nome": {"$regex": "^TEST_"}})
        db.gestao_mov.delete_many({"item_id": iid, "office_id": EMP})
    s.post(f"{API}/espacos/ativo", json={"office_id": EMP})


def _novo(ctx, **kw):
    body = {"nome": f"TEST_prod_{uuid.uuid4().hex[:5]}", "preco": 12.5, **kw}
    r = ctx["s"].post(f"{API}/office/gestao/estoque", json=body)
    if r.status_code == 200:
        ctx["created"].append(r.json()["item_id"])
    return r


class TestEstoqueCodigo:
    def test_cria_sem_codigo_gera_ean_e_sku(self, ctx):
        r = _novo(ctx)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["codigo_barras"].startswith("2") and ean_ok(d["codigo_barras"]), d
        assert re.fullmatch(r"P\d{5,}", d["sku"]), d
        lst = ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"]
        it = next(i for i in lst if i["item_id"] == d["item_id"])
        assert it["codigo_barras"] == d["codigo_barras"] and it["sku"] == d["sku"]

    def test_dois_itens_codigos_distintos(self, ctx):
        a, b = _novo(ctx).json(), _novo(ctx).json()
        assert a["codigo_barras"] != b["codigo_barras"] and a["sku"] != b["sku"]

    def test_cria_com_codigo_mantem(self, ctx):
        cod = "789" + uuid.uuid4().hex[:0] + str(uuid.uuid4().int)[:10]
        r = _novo(ctx, codigo_barras=cod, sku="TESTSKU1")
        assert r.status_code == 200, r.text
        assert r.json()["codigo_barras"] == cod and r.json()["sku"] == "TESTSKU1"
        ctx["cod_fixo"] = cod

    def test_codigo_duplicado_409(self, ctx):
        r = _novo(ctx, codigo_barras=ctx["cod_fixo"])
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "PD-01"

    def test_gerar_codigo_item_sem_codigo_e_idempotente(self, ctx):
        r = _novo(ctx, codigo_barras="X", sku="")
        iid = r.json()["item_id"]
        # remove o código via PATCH (codigo vazio)
        p = ctx["s"].patch(f"{API}/office/gestao/estoque/{iid}", json={"codigo_barras": ""})
        assert p.status_code == 200, p.text
        lst = ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"]
        assert next(i for i in lst if i["item_id"] == iid)["codigo_barras"] == ""
        g = ctx["s"].post(f"{API}/office/gestao/estoque/{iid}/gerar-codigo")
        assert g.status_code == 200, g.text
        c1 = g.json()["codigo_barras"]
        assert ean_ok(c1) and c1.startswith("2")
        g2 = ctx["s"].post(f"{API}/office/gestao/estoque/{iid}/gerar-codigo").json()
        assert g2["codigo_barras"] == c1
        lst = ctx["s"].get(f"{API}/office/gestao/estoque").json()["itens"]
        assert next(i for i in lst if i["item_id"] == iid)["codigo_barras"] == c1
        ctx["iid_ger"] = iid

    def test_gerar_codigo_404(self, ctx):
        assert ctx["s"].post(f"{API}/office/gestao/estoque/it_naoexiste/gerar-codigo").status_code == 404


class TestEtiquetas:
    @pytest.mark.parametrize("tam", ["50x30", "40x25", "60x40", "100x50"])
    def test_pdf_tamanhos_paginas(self, ctx, tam):
        ids = ctx["created"][:2]
        for preco in ("true", "false"):
            r = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": ",".join(ids), "qtd": 2, "tam": tam, "preco": preco})
            assert r.status_code == 200, r.text[:200]
            assert r.headers["content-type"].startswith("application/pdf")
            assert r.content[:4] == b"%PDF"
            pages = len(re.findall(rb"/Type\s*/Page[^s]", r.content))
            assert pages == 4, pages

    def test_pdf_token_query(self, ctx):
        r = requests.get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": ctx["created"][0], "qtd": 1, "token": ctx["tok"]})
        assert r.status_code == 200 and r.content[:4] == b"%PDF"

    def test_pdf_sem_auth_401(self, ctx):
        r = requests.get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": ctx["created"][0]})
        assert r.status_code == 401

    def test_pdf_ids_desconhecidos_404(self, ctx):
        r = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": "it_x1,it_x2"})
        assert r.status_code == 404

    def test_pdf_codigo_nao_ean_code128(self, ctx):
        r = ctx["s"].get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": ctx["created"][3]})
        assert r.status_code == 200 and r.content[:4] == b"%PDF"

    def test_pdf_espaco_nao_empresa_403(self, ctx):
        s = ctx["s"]
        esp = s.get(f"{API}/espacos").json()
        lst = esp.get("espacos") if isinstance(esp, dict) else esp
        outro = next((e for e in lst if (e.get("kind") or e.get("tipo")) not in ("empresa",) and (e.get("office_id") or e.get("id")) != EMP), None)
        if not outro:
            pytest.skip(f"sem espaço não-empresa: {str(esp)[:300]}")
        oid = outro.get("office_id") or outro.get("id")
        assert s.post(f"{API}/espacos/ativo", json={"office_id": oid}).status_code == 200
        try:
            r = s.get(f"{API}/office/gestao/estoque/etiquetas.pdf", params={"ids": ctx["created"][0]})
            assert r.status_code == 403, r.text
            assert r.json()["detail"]["codigo"] == "GE-01"
        finally:
            s.post(f"{API}/espacos/ativo", json={"office_id": EMP})
