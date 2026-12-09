# Iter215: requerimento_beneficio com valor estimado por regra de transição + catálogo do consumidor
import os, sys, re
from datetime import date
import pytest, requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402

HOJE = date(2026, 12, 10)


def _brl2f(s):
    m = re.search(r"R\$\s*([\d\.]+,\d{2})", s)
    return float(m.group(1).replace(".", "").replace(",", ".")) if m else None


def _res(**d):
    return M.requerimento_beneficio(d, HOJE)


def _get(r, k):
    return r.get(k) if isinstance(r, dict) else None


def _resumo(r):
    return dict((x["rotulo"], x["valor"]) if isinstance(x, dict) else tuple(x) for x in r["resumo"])


def _txt(r):
    return " ".join(str(a) for a in r.get("achados", []))


# Motor: estimativa por regra
class TestMotorRequerimento:
    @pytest.mark.parametrize("ben,sexo,nasc,anos,media", [
        ("tempo", "m", "10/05/1963", 38, 4500), ("tempo", "f", "02/03/1968", 31, 3200),
        ("idade", "f", "20/01/1962", 16, 2100), ("especial", "m", "15/08/1966", 33, 6000)])
    def test_tabela_e_resumo(self, ben, sexo, nasc, anos, media):
        r = _res(beneficio=ben, sexo=sexo, nascimento=nasc, tempo_anos=str(anos), media_atual=str(media))
        rs = _resumo(r)
        assert "Valor estimado da aposentadoria" in rs, rs
        assert "por mês" in rs["Valor estimado da aposentadoria"] and "a partir de" in rs["Valor estimado da aposentadoria"]
        t = r.get("tabela")
        assert t and t["titulo"] == "Valor estimado em cada regra"
        assert t["colunas"] == ["Regra", "Quando cumpre", "Percentual", "Valor estimado"]
        assert len(t["linhas"]) >= 1
        sm_, teto_ = M.sm((2026, 12)), M.teto((2026, 12))
        for ln in t["linhas"]:
            v = _brl2f(ln[3])
            assert v is not None and sm_ - 0.01 <= v <= teto_ + 0.01, (ln, sm_, teto_)
            assert ln[2].endswith("%")
        print(ben, rs["Valor estimado da aposentadoria"], [l for l in t["linhas"]])

    def test_valor_minimo_para_media_baixa(self):
        r = _res(beneficio="tempo", sexo="f", nascimento="02/03/1966", tempo_anos="32", media_atual="900")
        for ln in r["tabela"]["linhas"]:
            assert abs(_brl2f(ln[3]) - M.sm((2026, 12))) < 0.02

    def test_teto_para_media_alta(self):
        r = _res(beneficio="tempo", sexo="m", nascimento="10/05/1960", tempo_anos="45", media_atual="20000")
        assert max(_brl2f(l[3]) for l in r["tabela"]["linhas"] if l[3].startswith("R$")) <= M.teto((2026, 12)) + 0.01

    @pytest.mark.parametrize("faltando", ["nascimento", "media_atual", "tempo_anos", "sexo"])
    def test_sem_dados_alerta_cnis(self, faltando):
        d = dict(beneficio="tempo", sexo="m", nascimento="10/05/1963", tempo_anos="38", media_atual="4500")
        d.pop(faltando)
        r = M.requerimento_beneficio(d, HOJE)
        assert not r.get("tabela")
        assert "Envie o CNIS" in _txt(r)
        assert "Valor estimado da aposentadoria" not in _resumo(r)

    def test_beneficio_nao_aposentadoria_sem_estimativa(self):
        r = _res(beneficio="bpc")
        assert not r.get("tabela") and "Envie o CNIS" not in _txt(r)

    def test_beneficio_invalido(self):
        with pytest.raises(M.Entrada):
            _res(beneficio="xyz")


# Catálogo do consumidor
class TestCatalogo:
    def test_catalogo_consumidor_tem_requerimento(self):
        r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": "consumidor"}, timeout=30)
        assert r.status_code == 200
        s = r.text
        assert "requerimento-beneficio" in s
        assert "Pedir o meu benefício ao INSS — documentos, passo a passo e valor estimado" in s
        j = r.json()
        found = []

        def walk(o, grupo=None):
            if isinstance(o, dict):
                g = o.get("grupo") or o.get("nome") or o.get("titulo") or grupo
                if o.get("slug") == "requerimento-beneficio":
                    found.append((grupo, o))
                for v in o.values():
                    walk(v, g if ("itens" in o or "servicos" in o) else grupo)
            elif isinstance(o, list):
                for v in o:
                    walk(v, grupo)
        walk(j)
        assert found, "slug não encontrado"
        print("grupo/item:", found[0][0], {k: found[0][1].get(k) for k in ("nome", "descricao", "preco_centavos", "centavos")})
        assert found[0][1].get("descricao")

    def test_esquema_motor_consumidor(self):
        r = requests.get(f"{BASE_URL}/api/motores/requerimento-beneficio/esquema", timeout=30)
        print(r.status_code, r.text[:300])
        assert r.status_code in (200, 401)
