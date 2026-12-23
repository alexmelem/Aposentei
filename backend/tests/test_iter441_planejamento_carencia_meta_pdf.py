# iter441: Planejamento — carência (180) por cenário, meta (Já alcança / mínimo / busca binária), PDF com aviso de projeção; restaura a config do demo
import io
import os
import sys
from datetime import date

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
OFF, CASO = "of_demo_escritorio", "cs_demo_escritorio"
URL = f"{API}/casos/{CASO}/planejamento"


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login demo falhou {r.status_code}")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30).status_code == 200
    orig = requests.get(URL, headers=H, timeout=120)
    assert orig.status_code == 200, orig.text
    o = orig.json()
    yield {"H": H, "orig": o}
    rr = requests.put(URL, headers=H, json={"cenarios": o["cenarios_cfg"], "valor_desejado": o.get("valor_desejado")}, timeout=180)
    print("restore", rr.status_code)


def _put(ctx, cens, desejado=None):
    r = requests.put(URL, headers=ctx["H"], json={"cenarios": cens, "valor_desejado": desejado}, timeout=180)
    assert r.status_code == 200, r.text
    return r.json()


def _cens(piso, teto):
    return [{"id": "parar", "nome": "TEST_ parar", "categoria": "parar", "salario": 0},
            {"id": "minimo", "nome": "TEST_ minimo", "categoria": "individual", "salario": piso},
            {"id": "teto", "nome": "TEST_ teto", "categoria": "individual", "salario": teto}]


def _maxval(res):
    return max([g["valor"] for g in res["regras"] if g["valor"]] or [0])


class TestCarenciaApi:
    def test_carencia_estrutura(self, ctx):
        for x in ctx["orig"]["resultados"]:
            c = x["carencia"]
            assert c["necessario"] == 180 and isinstance(c["hoje"], int)
            assert c["falta"] == max(0, 180 - c["hoje"])
            assert c["texto"].startswith(f"Carência: {c['hoje']} de 180" if c["falta"] else f"Carência cumprida: {c['hoje']}")
            for g in x["regras"]:
                assert "carencia" in g and "carencia_texto" in g
        print("carencia demo:", ctx["orig"]["resultados"][0]["carencia"])


class TestMeta:
    def test_meta_tres_ramos(self, ctx):
        piso, teto = ctx["orig"]["piso"], ctx["orig"]["teto"]
        d = _put(ctx, _cens(piso, teto))
        res = {x["id"]: x for x in d["resultados"]}
        vp, vm, vt = _maxval(res["parar"]), _maxval(res["minimo"]), _maxval(res["teto"])
        print("max parar/min/teto:", vp, vm, vt)
        # 1) já alcança sem contribuir
        if vp:
            m = _put(ctx, _cens(piso, teto), round(vp - 1, 2))["meta"]
            assert m["texto"].startswith("Já alcança"), m["texto"]
            assert m["salario"] == 0 and m["mensal"] == 0 and m["valor"] >= vp - 1 - 0.01
        # 2) alcança pelo mínimo
        if vm > vp + 2:
            alvo = round((vp + vm) / 2, 2)
            m = _put(ctx, _cens(piso, teto), alvo)["meta"]
            assert m["texto"].startswith("Contribuindo pelo salário mínimo"), m["texto"]
            assert m["salario"] == piso and m["valor"] >= alvo - 0.01
        # 3) busca binária: valor >= desejado
        if vt > vm + 2:
            alvo = round((vm + vt) / 2, 2)
            m = _put(ctx, _cens(piso, teto), alvo)["meta"]
            print("META binaria:", m["texto"])
            assert m["alcanca"] and m["texto"].startswith("Para receber"), m["texto"]
            assert m["valor"] >= alvo - 0.005, (m["valor"], alvo)
            assert piso < m["salario"] <= teto
            # quase mínimo: R$ 5 a menos de base não deve chegar lá
            d2 = _put(ctx, [{"id": "abaixo", "nome": "TEST_ abaixo", "categoria": "individual", "salario": round(m["salario"] - 5, 2)}])
            assert _maxval(d2["resultados"][0]) < alvo, "salário da meta não é o menor"


def _args(car0):
    import simulacao  # noqa
    return dict(sexo="F", nasc=date(1958, 3, 10), tc0=200, tce=150, hoje=date(2026, 12, 1), soma_media=3000 * 100, n_media=100, m80=3200,
                cats=["geral"], extra={"esp": 0, "grau_especial": 25, "mag": 0, "tc98": 0}, piso=1518.0, teto=8157.41, car0=car0)


class TestCarenciaUnit:
    def test_contribuindo_adia_ate_180(self):
        import planejamento as P
        r = P.projetar({"id": "m", "categoria": "individual", "salario": 1518}, **_args(100))
        assert r["carencia"]["falta"] == 80 and "completadas em 08/2033" in r["carencia"]["texto"], r["carencia"]
        idade = [g for g in r["regras"] if "idade" in g["regra"].lower()]
        assert idade, [g["regra"] for g in r["regras"]]
        g = idade[0]
        print("idade:", g)
        assert g["data"] == "08/2033" and g["meses_ate"] == 80 and g["carencia"] == 180
        assert "adiada" in g["carencia_texto"] and g["valor"]
        for g in r["regras"]:
            assert g["carencia"] == 180 and g["meses_ate"] >= 80

    def test_parar_sem_carencia_nao_alcanca(self):
        import planejamento as P
        r = P.projetar({"id": "p", "categoria": "parar", "salario": 0}, **_args(100))
        assert "nenhuma aposentadoria programada" in r["carencia"]["texto"]
        assert r["primeira"] is None and r["maior"] is None
        for g in r["regras"]:
            assert g["valor"] is None and "carência insuficiente" in g["carencia_texto"]

    def test_mei_conta_carencia(self):
        import planejamento as P
        r = P.projetar({"id": "mei", "categoria": "mei", "salario": 0}, **_args(100))
        idade = [g for g in r["regras"] if "idade" in g["regra"].lower()]
        assert idade and idade[0]["data"] == "08/2033" and idade[0]["valor"]

    def test_carencia_completa_sem_texto(self):
        import planejamento as P
        r = P.projetar({"id": "m", "categoria": "individual", "salario": 1518}, **_args(466))
        assert r["carencia"]["falta"] == 0 and all(not g["carencia_texto"] for g in r["regras"])


class TestPdf:
    def test_pdf_aviso_projecao_e_carencia(self, ctx):
        from pypdf import PdfReader
        piso, teto = ctx["orig"]["piso"], ctx["orig"]["teto"]
        _put(ctx, _cens(piso, teto), 3000)
        r = requests.post(f"{URL}/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200
        p = requests.get(f"{BASE_URL}{r.json()['url']}", timeout=180)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        txt = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages)
        flat = " ".join(txt.split())
        assert "projeção" in flat, flat[:500]
        assert "Se a lei mudar" in flat and "refazer o planejamento" in flat, "aviso de projeção/refazer ausente"
        assert flat.count("Carência") >= 3, flat.count("Carência:")
        assert "180" in flat
