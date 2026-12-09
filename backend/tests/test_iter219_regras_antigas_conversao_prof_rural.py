# Iter219: regras antigas (proporcional EC 20/1998, professor, rural), conversão do tempo especial no requerimento e benefícios professor/rural/híbrida. Sem IA.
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
DESDE_EC = S._idade_meses(EC, HOJE)


def _req(**d):
    return M.rodar("requerimento_beneficio", d, HOJE)


def _nomes(r):
    return [l[0] for l in r["tabela"]["linhas"]]


def _ach(r):
    return " ".join(a["texto"] for a in r["achados"])


def _sim(sexo, nasc, tc_ec, cat="geral", extra=None):
    return {x["regra"]: x for x in S.simular(sexo, nasc, tc_ec + DESDE_EC, tc_ec, HOJE, True, 500000, cat, extra)["regras"]}


# Simulação: direito adquirido antigo
class TestDireitoAdquiridoAntigo:
    @pytest.mark.parametrize("sexo", ["M", "F"])
    def test_proporcional_alcancavel(self, sexo):
        # proporcional precisa aparecer para algum tempo em 2019 abaixo dos 35/30 anos (idade 64 em 2019)
        # agora o tempo até 16/12/1998 é informado (tc98); 29/24 anos em 1998 → pedágio pequeno, cumprido antes dos 35/30
        base = 360 if sexo == "M" else 300
        hits = [t for t in range(base, 420 if sexo == "M" else 360) if "adq_proporcional" in _sim(sexo, date(1955, 1, 1), t, "geral", {"tc98": base - 12})]
        assert hits

    def test_proporcional_nao_aparece_com_35(self):
        assert "adq_proporcional" not in _sim("M", date(1955, 1, 1), 430)

    def test_professor_adquirido_pontos_e_fator(self):
        # mulher 54a10m em 2019, 27 anos de magistério em 2019: 81 pontos e 25 anos de magistério
        tc_ec = 27 * 12
        r = _sim("F", date(1965, 1, 1), tc_ec, "professor", {"mag": tc_ec + DESDE_EC})
        assert r["adq_professor_pontos"]["nome"] == "Direito adquirido: professor 81/91 (sem fator)" and r["adq_professor_pontos"]["percentual"] == 100
        assert r["adq_professor"]["nome"] == "Direito adquirido: professor (com fator)" and r["adq_professor"]["percentual"] is None

    def test_professor_sem_magisterio_suficiente(self):
        tc_ec = 20 * 12
        r = _sim("F", date(1965, 1, 1), tc_ec, "professor", {"mag": tc_ec + DESDE_EC})
        assert "adq_professor" not in r and "adq_professor_pontos" not in r

    def test_rural_adquirido(self):
        r = _sim("M", date(1955, 1, 1), 15, "rural", {"rur": 300})  # rural em 2019 = 300 - 85 = 215 meses
        assert r["adq_rural"]["nome"] == "Direito adquirido: idade rural (regra antiga)"

    def test_rural_adquirido_menor_idade(self):
        r = _sim("M", date(1962, 1, 1), 15, "rural", {"rur": 300})  # 57 anos em 2019
        assert "adq_rural" not in r


# Requerimento: conversão do tempo especial em comum até 13/11/2019
class TestConversaoEspecial:
    @pytest.mark.parametrize("sexo,grau,fator", [("m", "25", "1,4"), ("f", "25", "1,2"), ("m", "20", "1,75"), ("f", "20", "1,5"), ("m", "15", "2,33"), ("f", "15", "2,0")])
    def test_fatores(self, sexo, grau, fator):
        r = _req(beneficio="especial", sexo=sexo, nascimento="10/05/1968", tempo_anos="28", media_atual="4000", tempo_especial_anos="10", grau_especial=grau)
        assert any(n.endswith("(com tempo especial convertido)") for n in _nomes(r)), _nomes(r)
        assert f"× {fator} =" in _ach(r), _ach(r)
        assert "13/11/2019" in _ach(r)

    def test_bonus_so_ate_2019(self):
        # 10 anos especiais, grau 25, homem: bônus de 4 anos (48 meses)
        r = _req(beneficio="especial", sexo="m", nascimento="10/05/1968", tempo_anos="28", media_atual="4000", tempo_especial_anos="10", grau_especial="25")
        # só o tempo especial até 13/11/2019 converte (o que passou depois, supondo o mesmo trabalho, não): 10 anos - 7a1m = 2a11m × 0,4
        assert "Conversão do tempo especial: 2 anos e 11 meses" in _ach(r), _ach(r)

    def test_sem_tempo_especial_sem_conversao(self):
        r = _req(beneficio="especial", sexo="m", nascimento="10/05/1968", tempo_anos="28", media_atual="4000")
        assert not any("convertido" in n for n in _nomes(r))


# Requerimento: professor, rural e híbrida
class TestProfessorRuralHibrida:
    def test_professor_regras_e_cumprimento(self):
        r = _req(beneficio="professor", sexo="f", nascimento="10/05/1972", tempo_anos="24", tempo_magisterio_anos="24", media_atual="4000")
        assert any(n.startswith("Professor:") for n in _nomes(r)), _nomes(r)
        cp = r["cumprimento"]
        if "rofessor" in cp["regra"]:
            assert cp["itens"][1]["rotulo"] == "Tempo de magistério" and cp["itens"][1]["precisa"].startswith("25 anos")

    def test_professor_sem_magisterio_alerta(self):
        r = _req(beneficio="professor", sexo="f", nascimento="10/05/1972", tempo_anos="24", media_atual="4000")
        assert "Informe o tempo de magistério" in _ach(r)

    def test_rural_salario_minimo(self):
        r = _req(beneficio="rural", sexo="m", nascimento="10/05/1964", tempo_anos="2", tempo_rural_anos="20", media_atual="3000")
        lin = {l[0]: l for l in r["tabela"]["linhas"]}
        assert "Aposentadoria rural por idade" in lin, list(lin)
        assert lin["Aposentadoria rural por idade"][2] == "salário mínimo" and lin["Aposentadoria rural por idade"][3] == "R$ 1.621,00", lin["Aposentadoria rural por idade"]

    def test_rural_cumprimento_carencia_soma(self):
        r = _req(beneficio="rural", sexo="m", nascimento="10/05/1964", tempo_anos="2", tempo_rural_anos="20", media_atual="3000")
        it = {i["rotulo"]: i for i in r["cumprimento"]["itens"]}
        assert "rural" in r["cumprimento"]["regra"].lower(), r["cumprimento"]["regra"]
        assert "Tempo rural" in it or "Tempo rural + urbano" in it, list(it)
        assert it["Carência"]["tem"].startswith("264 ") and "atividade rural" in it["Carência"]["tem"]

    def test_hibrida(self):
        r = _req(beneficio="hibrida", sexo="m", nascimento="10/05/1960", tempo_anos="8", tempo_rural_anos="9", media_atual="3000")
        assert "Aposentadoria híbrida (rural + urbana)" in _nomes(r), _nomes(r)

    def test_hibrida_nao_conta_mes_em_dobro(self):
        # 5 anos urbanos + 5 rurais, 66 anos: faltam 5 anos (60 meses) para os 15 -> híbrida só em ~12/2031 (bug: 06/2029, mês contado 2x)
        r = _req(beneficio="hibrida", sexo="m", nascimento="10/05/1960", tempo_anos="5", tempo_rural_anos="5", media_atual="3000")
        lin = {l[0]: l[1] for l in r["tabela"]["linhas"]}
        d = lin.get("Aposentadoria híbrida (rural + urbana)")
        assert d and int(d[-4:]) >= 2031, f"híbrida em {d}: o mesmo mês futuro conta como urbano E rural"

    @pytest.mark.parametrize("b", ["rural", "hibrida"])
    def test_rural_sem_tempo_alerta(self, b):
        r = _req(beneficio=b, sexo="m", nascimento="10/05/1960", tempo_anos="20", media_atual="3000")
        assert "Informe o tempo de atividade rural" in _ach(r)

    def test_formulario_campos(self):
        campos = {c["id"]: c for c in M.ESQUEMAS["requerimento_beneficio"]["campos"]}
        assert {"professor", "rural", "hibrida"} <= {o["v"] for o in campos["beneficio"]["opcoes"]}
        assert campos["tempo_magisterio_anos"]["se"] == {"beneficio": ["professor"]}
        assert campos["tempo_rural_anos"]["se"] == {"beneficio": ["rural", "hibrida"]}


# API real: requerimento professor/rural/híbrida via preview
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


class TestAPI:
    @pytest.mark.parametrize("dados", [
        {"beneficio": "professor", "sexo": "f", "nascimento": "10/05/1972", "tempo_anos": "24", "tempo_magisterio_anos": "24", "media_atual": "4000"},
        {"beneficio": "rural", "sexo": "m", "nascimento": "10/05/1964", "tempo_anos": "2", "tempo_rural_anos": "20", "media_atual": "3000"},
        {"beneficio": "hibrida", "sexo": "m", "nascimento": "10/05/1960", "tempo_anos": "8", "tempo_rural_anos": "9", "media_atual": "3000"},
        {"beneficio": "especial", "sexo": "m", "nascimento": "10/05/1968", "tempo_anos": "28", "tempo_especial_anos": "10", "grau_especial": "25", "media_atual": "4000"},
    ])
    def test_api(self, cli, dados):
        r = cli.post(f"{BASE_URL}/api/motores/requerimento-beneficio", json={"dados": dados})
        assert r.status_code == 200, r.text
        j = r.json(); cli.rids.append(j["rid"])
        assert j["tabela"]["linhas"] and j.get("cumprimento") and "_id" not in j
