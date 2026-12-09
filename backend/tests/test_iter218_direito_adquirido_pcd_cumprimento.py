# Iter218: base normativa INSS (Portarias 990-999, IN 170/188/203), direito adquirido na simulação, aposentadoria PcD (LC 142) e cartão "cumprimento" + PDF. Sem IA.
import os, re, subprocess, sys
from datetime import date
import pytest, requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402
import simulacao as S  # noqa: E402

HOJE = date(2026, 12, 10)
EC = date(2019, 11, 13)


def _bl(m):
    return " | ".join(M.BASE_LEGAL[m])


# Base normativa: portarias nos motores certos
class TestBaseLegal:
    @pytest.mark.parametrize("motor,itens", [
        ("carta", ["997"]), ("pagamento", ["992", "138/2022", "74/2014"]), ("pagamento_requerimento", ["992", "993"]),
        ("bpc", ["991", "994"]), ("auxilio_acidente", ["991", "994", "999"]),
        ("requerimento_beneficio", ["EC 103/2019, arts. 15 a 21 e 26", "Anexo IV", "128/2022", "170/2024", "188/2025", "203/2026", "993"]),
        ("planejamento", ["990", "998"]), ("guia_atraso", ["990"])])
    def test_portarias(self, motor, itens):
        t = _bl(motor)
        for i in itens:
            assert i in t, (motor, i, t)

    def test_normas_inss(self):
        assert isinstance(M.NORMAS_INSS, dict) and len(M.NORMAS_INSS) >= 10
        t = " ".join(M.NORMAS_INSS)
        for n in ("990", "991", "992", "993", "994", "996", "997", "998", "999", "138/2022", "74/2014", "203/2026"):
            assert n in t, n

    def test_rodar_traz_base_legal(self):
        r = M.rodar("requerimento_beneficio", {"beneficio": "tempo", "sexo": "m", "nascimento": "01/01/1960", "tempo_anos": "40", "media_atual": "4000"}, HOJE)
        assert any("993" in x for x in r["base_legal"])

    def test_prompt_conferencia(self):
        src = open("/app/backend/server.py", encoding="utf-8").read()
        i = src.index("CONFERENCE_PROMPT = (")
        p = src[i:i + 6000]
        for n in ("170/2024", "188/2025", "203/2026", "990/2022", "991/2022", "992/2022", "993/2022", "994/2022", "996/2022", "997/2022", "998/2022", "999/2022"):
            assert n in p, n


def _sim(sexo, nasc, tc_hoje, tc_ec, cat="geral", extra=None):
    return {r["regra"]: r for r in S.simular(sexo, nasc, tc_hoje, tc_ec, HOJE, True, 500000, cat, extra)["regras"]}


# Simulação: regras antigas (direito adquirido em 13/11/2019)
class TestDireitoAdquirido:
    def test_homem_35_anos_96_pontos(self):
        r = _sim("M", date(1958, 1, 1), 37 * 12 + 1, 36 * 12)  # 61 anos + 36 = 97 pontos em 2019
        for k, nome in (("adq_85_95", "Direito adquirido: regra 86/96 (sem fator)"), ("adq_tempo", "Direito adquirido: aposentadoria por tempo (com fator)")):
            assert k in r and r[k]["nome"] == nome
            assert r[k]["cumpre_em"] == "2019-11-13" and r[k]["ja_cumpre"] is True and r[k]["adquirido"] is True
        assert r["adq_85_95"]["percentual"] == 100 and r["adq_85_95"]["valor_estimado_centavos"] == 500000
        assert 0 < r["adq_tempo"]["fator"] < 2 and r["adq_tempo"]["valor_estimado_centavos"] == int(500000 * r["adq_tempo"]["percentual"] / 100)

    def test_homem_35_sem_pontos(self):
        r = _sim("M", date(1965, 1, 1), 43 * 12, 36 * 12)  # 54 anos em 2019: 90 pontos
        assert "adq_tempo" in r and "adq_85_95" not in r

    def test_idade_antiga(self):
        r = _sim("M", date(1950, 1, 1), 20 * 12, 16 * 12)
        assert "adq_idade" in r and r["adq_idade"]["percentual"] == 86
        rf = _sim("F", date(1958, 6, 1), 20 * 12, 16 * 12)  # mulher: 60 anos em 2019
        assert "adq_idade" in rf

    def test_especial_adquirido(self):
        r = _sim("M", date(1970, 1, 1), 30 * 12, 23 * 12, "especial", {"esp": 30 * 12, "grau_especial": 15})
        assert "adq_especial" in r and r["adq_especial"]["nome"] == "Direito adquirido: especial de 15 anos (regra antiga)"
        assert r["adq_especial"]["percentual"] == 100

    def test_sem_direito_adquirido(self):
        r = _sim("M", date(1985, 1, 1), 15 * 12, 8 * 12)
        assert not any(k.startswith("adq_") for k in r)

    def test_planejamento_ok(self):
        r = M.rodar("planejamento", {"sexo": "m", "nascimento": "10/05/1958", "tempo_anos": 42, "media_atual": 4000, "objetivo": "maior",
                                     "forma": "pro_labore", "contribuicao_atual": 3000, "simples": "sim", "linhas": []}, HOJE)
        assert r.get("titulo") and r.get("achados") is not None


def _req(**d):
    return M.rodar("requerimento_beneficio", d, HOJE)


PCD = dict(beneficio="pcd", sexo="m", nascimento="10/05/1975", tempo_anos="30", media_atual="4000", tempo_pcd_anos="30")


# Requerimento: aposentadoria da pessoa com deficiência (LC 142) e cartão "cumprimento"
class TestPcdCumprimento:
    @pytest.mark.parametrize("gd", ["grave", "moderada", "leve"])
    def test_regras_pcd(self, gd):
        r = _req(**{**PCD, "grau_deficiencia": gd})
        nomes = [l[0] for l in r["tabela"]["linhas"]]
        assert any(n.startswith("Pessoa com deficiência: por tempo") for n in nomes), nomes
        assert "LC 142/2013" in " ".join(a["texto"] for a in r["achados"])
        assert r["cumprimento"]["itens"][1]["rotulo"] == "Tempo de contribuição com deficiência" or "deficiência" not in r["cumprimento"]["regra"]

    def test_pcd_grave_homem_25(self):
        r = _req(**{**PCD, "grau_deficiencia": "grave", "tempo_anos": "26", "tempo_pcd_anos": "26"})
        cp = r["cumprimento"]
        assert cp["regra"] == "Pessoa com deficiência: por tempo" and cp["data"] == "já cumpre" and cp["percentual"] == 100
        it = {i["rotulo"]: i for i in cp["itens"]}
        assert it["Carência"]["precisa"].startswith("180") and it["Carência"]["ok"] is True and it["Carência"]["pct"] == 100
        assert "Tempo de contribuição com deficiência" in it and it["Tempo de contribuição com deficiência"]["ok"] is True
        assert it["Idade"]["precisa"].startswith("não exige idade mínima")

    def test_pcd_sem_tempo_alerta(self):
        r = _req(**{**PCD, "tempo_pcd_anos": "0", "grau_deficiencia": "leve"})
        assert "Informe o tempo com deficiência" in " ".join(a["texto"] for a in r["achados"])

    def test_cumprimento_maior_valor(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="33", media_atual="4000")
        cp = r["cumprimento"]
        vals = [g["valor"] for g in r["grafico"]]
        assert cp["valor"] == max(vals)
        assert [i["rotulo"] for i in cp["itens"]] == ["Carência", "Tempo de contribuição", "Idade"]
        assert dict(r["resumo"]).get("Regra mais vantajosa", "").startswith(cp["regra"]) if isinstance(r["resumo"], list) and r["resumo"] and isinstance(r["resumo"][0], (list, tuple)) else True

    def test_resumo_regra_mais_vantajosa(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="33", media_atual="4000")
        s = str(r.get("resumo")) + str(r.get("blocos"))
        assert "Regra mais vantajosa" in s

    def test_fator_na_tabela(self):
        # homem com 35 anos em 2019 e poucos pontos: direito adquirido com fator e pedágio
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1965", tempo_anos="43", media_atual="4000")
        lin = {l[0]: l for l in r["tabela"]["linhas"]}
        assert "Direito adquirido: aposentadoria por tempo (com fator)" in lin, list(lin)
        l = lin["Direito adquirido: aposentadoria por tempo (com fator)"]
        assert "fator" in l[2] and l[3].startswith("R$")

    def test_valor_estimado_resumo_nao_zero(self):
        # BUG candidato: a 1ª regra (mais cedo) é a do fator: o resumo "Valor estimado" não deve mostrar R$ 0,00
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1965", tempo_anos="43", media_atual="4000")
        s = str(r.get("resumo")) + str(r.get("blocos"))
        assert "R$ 0,00" not in s, s[:800]


    @pytest.mark.parametrize("hoje,nasc", [(date(2026, 12, 9), "10/05/1975"), (date(2026, 12, 30), "30/05/1975")])
    def test_data_idade_no_mes_do_aniversario(self, hoje, nasc):
        # BUG: 65 anos em 10/05/2040 (ou 30/05/2040) mas a tabela mostra o mês seguinte quando hoje.day < dia do nascimento ou dia > 28
        r = M.rodar("requerimento_beneficio", dict(beneficio="idade", sexo="m", nascimento=nasc, tempo_anos="20", media_atual="4000"), hoje)
        lin = {l[0]: l[1] for l in r["tabela"]["linhas"]}
        assert lin["Aposentadoria por idade"] == nasc[:2] + "/05/2040", lin


# API + PDF: "A regra mais vantajosa para você" e "Compare as regras"
@pytest.fixture(scope="module")
def cli():
    subprocess.run([sys.executable, "/app/backend/tests/ui_setup_iter208.py", "up"], check=True)
    s = requests.Session()
    tok = s.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}).json()["session_token"]
    s.headers["Authorization"] = f"Bearer {tok}"
    s.rids = []
    assert s.post(f"{BASE_URL}/api/servicos/requerimento-beneficio/usar-ilimitado").status_code == 200
    yield s
    from pymongo import MongoClient
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    print("rids apagados", db.motor_resultados.delete_many({"rid": {"$in": s.rids}}).deleted_count)
    subprocess.run([sys.executable, "/app/backend/tests/ui_setup_iter208.py", "down"], check=True)


class TestPDF:
    def test_pdf_cumprimento(self, cli):
        r = cli.post(f"{BASE_URL}/api/motores/requerimento-beneficio", json={"dados": {**PCD, "grau_deficiencia": "moderada", "tempo_anos": "28", "tempo_pcd_anos": "20"}})
        assert r.status_code == 200, r.text
        j = r.json(); cli.rids.append(j["rid"])
        assert j.get("cumprimento") and len(j["cumprimento"]["itens"]) == 3
        p = cli.get(f"{BASE_URL}/api/motores/resultado/{j['rid']}/pdf")
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        open("/tmp/iter218.pdf", "wb").write(p.content)
        flat = re.sub(r"\s+", " ", subprocess.run(["pdftotext", "-layout", "/tmp/iter218.pdf", "-"], capture_output=True, text=True).stdout)
        assert "A regra mais vantajosa para você" in flat and "Compare as regras" in flat
        assert ("cumprido" in flat or "falta" in flat) and "tem " in flat and "precisa " in flat
        assert j["cumprimento"]["regra"] in flat
        assert flat.index("A regra mais vantajosa") < flat.index("Compare as regras")
