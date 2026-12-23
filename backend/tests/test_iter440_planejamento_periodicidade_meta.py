# iter440: Planejamento (periodicidade mensal/trimestral/semestral, valor desejado -> meta, retorno_meses) no caso demo do escritório; restaura a config original
import os

import pytest
import requests
from dotenv import load_dotenv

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
    # restaura a config original do demo
    rr = requests.put(URL, headers=H, json={"cenarios": o["cenarios_cfg"], "valor_desejado": o.get("valor_desejado")}, timeout=180)
    print("restore", rr.status_code)


def _put(ctx, cens, desejado=None):
    return requests.put(URL, headers=ctx["H"], json={"cenarios": cens, "valor_desejado": desejado}, timeout=180)


class TestPlanejamento:
    def test_get_estrutura(self, ctx):
        o = ctx["orig"]
        assert [p["id"] for p in o["periodicidades"]] == ["mensal", "trimestral", "semestral"]
        assert o["falta"] == [], o["falta"]
        assert o["resultados"], "sem resultados"
        assert o["piso"] > 0 and o["teto"] > o["piso"]

    def test_periodicidades_e_meta(self, ctx):
        piso, teto = ctx["orig"]["piso"], ctx["orig"]["teto"]
        cens = [{"id": "minT", "nome": "TEST_ min trimestral", "categoria": "individual", "salario": piso, "periodicidade": "trimestral"},
                {"id": "tetoT", "nome": "TEST_ teto trimestral", "categoria": "individual", "salario": teto, "periodicidade": "trimestral"},
                {"id": "semS", "nome": "TEST_ semestral", "categoria": "individual", "salario": 3000, "periodicidade": "semestral"},
                {"id": "empM", "nome": "TEST_ empregado", "categoria": "empregado", "salario": 3000, "periodicidade": "semestral"},
                {"id": "parar", "nome": "TEST_ parar", "categoria": "parar", "salario": 0}]
        r = _put(ctx, cens, 3000)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["valor_desejado"] == 3000
        res = {x["id"]: x for x in d["resultados"]}
        mt = res["minT"]
        assert mt["periodicidade"] == "trimestral"
        assert abs(mt["parcela"] - round(mt["mensal"] * 3, 2)) < 0.02
        assert "a cada 3 meses" in mt["pagamento_texto"], mt["pagamento_texto"]
        tt = res["tetoT"]
        assert "só vale para quem contribui pelo salário mínimo" in tt["pagamento_texto"], tt["pagamento_texto"]
        ss = res["semS"]
        assert ss["periodicidade"] == "semestral" and abs(ss["parcela"] - round(ss["mensal"] * 6, 2)) < 0.02
        assert "Semestral" in ss["pagamento_texto"]
        em = res["empM"]
        assert em["periodicidade"] == "mensal" and em["pagamento_texto"] == "Desconto mensal em folha"
        assert res["parar"]["pagamento_texto"] == "" and res["parar"]["parcela"] == 0
        # retorno_meses presente e coerente em todas as regras
        for x in d["resultados"]:
            for g in x["regras"]:
                assert "retorno_meses" in g and isinstance(g["retorno_meses"], int)
                if g["valor"] and g["custo_ate"]:
                    assert g["retorno_meses"] * g["valor"] >= g["custo_ate"] - 0.01
        m = d["meta"]
        assert m and m["desejado"] == 3000 and isinstance(m["alcanca"], bool) and m["texto"]
        if m["alcanca"]:
            assert piso <= m["salario"] <= teto
        print("META:", m["texto"])
        # GET persiste
        g = requests.get(URL, headers=ctx["H"], timeout=120).json()
        assert g["valor_desejado"] == 3000
        assert {c["id"]: c.get("periodicidade") for c in g["cenarios_cfg"]}["minT"] == "trimestral"

    def test_meta_acima_do_teto(self, ctx):
        r = _put(ctx, [{"id": "a", "nome": "TEST_", "categoria": "individual", "salario": 2000}], 99999)
        assert r.status_code == 200, r.text
        m = r.json()["meta"]
        assert m["desejado"] == 99999
        assert ("teto" in m["texto"].lower())

    def test_validacao(self, ctx):
        bad = _put(ctx, [{"id": "a", "categoria": "individual", "salario": 2000, "periodicidade": "anual"}])
        assert bad.status_code == 422
        bad2 = _put(ctx, [{"id": "a", "categoria": "xpto", "salario": 2000}])
        assert bad2.status_code == 422
        bad3 = _put(ctx, [{"id": "a", "categoria": "individual", "salario": 2000}], -5)
        assert bad3.status_code == 422

    def test_pdf_link(self, ctx):
        r = requests.post(f"{URL}/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200
        u = r.json()["url"]
        p = requests.get(f"{BASE_URL}{u}", timeout=120)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:200]

    def test_sem_auth(self):
        assert requests.get(URL, timeout=30).status_code in (401, 403)
        assert requests.put(URL, json={"cenarios": [{"id": "a", "categoria": "parar"}]}, timeout=30).status_code in (401, 403)
