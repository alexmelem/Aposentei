# Iter216: requerimento - regra especial (25 anos + pontos/idade mínima), gráfico por regra, preço "na assinatura"
import os, sys
from datetime import date
import pytest, requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402

HOJE = date(2026, 12, 10)
BASE = dict(beneficio="especial", sexo="m", nascimento="05/03/1970", tempo_anos="25", media_atual="4000")


def _run(**d):
    return M.rodar("requerimento_beneficio", d, HOJE)


def _txt(r):
    return " ".join(str(a) for a in r.get("achados", []))


# Motor: aposentadoria especial com 25 anos de tempo especial
class TestEspecial:
    def test_linhas_especiais(self):
        r = _run(**BASE, tempo_especial_anos="25")
        nomes = [l[0] for l in r["tabela"]["linhas"]]
        print(nomes)
        assert "Especial: regra dos pontos" in nomes
        assert "Especial: idade mínima" in nomes
        assert len(nomes) > 2, "deve manter as regras gerais junto"

    def test_sem_tempo_especial_alerta(self):
        r = _run(**BASE)
        nomes = [l[0] for l in r["tabela"]["linhas"]]
        assert not any(n.startswith("Especial") for n in nomes)
        assert "tempo de trabalho com risco" in _txt(r)

    def test_tempo_especial_ignorado_fora_do_especial(self):
        d = dict(BASE, beneficio="tempo", tempo_especial_anos="25")
        r = _run(**d)
        assert not any(l[0].startswith("Especial") for l in r["tabela"]["linhas"])
        assert "tempo de trabalho com risco" not in _txt(r)

    @pytest.mark.parametrize("esp", ["25", "10", "30"])
    def test_variacoes_tempo_especial(self, esp):
        r = _run(**BASE, tempo_especial_anos=esp)
        assert r["tabela"]["linhas"]
        print(esp, [(l[0], l[1], l[3]) for l in r["tabela"]["linhas"]])

    def test_mulher_especial(self):
        r = _run(**dict(BASE, sexo="f"), tempo_especial_anos="25")
        nomes = [l[0] for l in r["tabela"]["linhas"]]
        print(nomes)
        assert any(n.startswith("Especial") for n in nomes)


# Motor: gráfico igual à tabela
class TestGrafico:
    @pytest.mark.parametrize("extra", [{"tempo_especial_anos": "25"}, {}])
    def test_grafico_igual_tabela(self, extra):
        r = _run(**BASE, **extra)
        g, t = r.get("grafico"), r["tabela"]["linhas"]
        assert isinstance(g, list) and len(g) == len(t)
        for p, l in zip(g, t):
            assert set(p) == {"regra", "data", "valor", "percentual", "sm"}  # iter221: 'sm' (salário mínimo, rural) adicionado
            assert p["regra"] == l[0] and p["data"] == l[1]
            assert f"{p['percentual']}%" == l[2]
            assert isinstance(p["valor"], (int, float)) and p["valor"] > 0
            assert M._brl(p["valor"]) == l[3]

    def test_sem_dados_sem_grafico(self):
        r = _run(beneficio="especial")
        assert "grafico" not in r and not r.get("tabela")

    def test_beneficio_sem_regra_sem_grafico(self):
        r = _run(beneficio="incapacidade")
        assert "grafico" not in r


# Esquema: campo tempo_especial_anos só para especial
def test_esquema_tempo_especial():
    e = M.esquema("requerimento_beneficio")
    campos = [c for g in (e.get("campos") or []) for c in ([g] if isinstance(g, dict) else g)]
    c = next((c for c in campos if c.get("id") == "tempo_especial_anos"), None)
    if c is None:
        import json
        assert "tempo_especial_anos" in json.dumps(e), "campo ausente do esquema"
        c = next(x for x in _walk(e) if x.get("id") == "tempo_especial_anos")
    assert c["se"] == {"beneficio": ["especial"]}
    assert c["tipo"] == "numero"


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


# Preço: requerimento-beneficio sem IA e sem preço avulso no catálogo
def test_catalogo_consumidor_requerimento():
    r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": "consumidor"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    itens = list(_walk(data))
    s = next((x for x in itens if x.get("slug") == "requerimento-beneficio"), None)
    assert s, "requerimento-beneficio ausente"
    print({k: v for k, v in s.items() if k in ("slug", "usa_ia", "creditos_ia", "centavos", "preco", "preco_centavos", "valor")})
    assert s.get("usa_ia") is False
    assert s.get("creditos_ia") == 0
