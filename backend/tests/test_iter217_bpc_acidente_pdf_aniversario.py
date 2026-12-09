# Iter217: datas pelo aniversário, grau especial 15/20/25, alerta de tempo especial, LTCAT, PDF "Compare as regras", BPC e auxílio-acidente
import os, re, subprocess, sys
from datetime import date
import pytest, requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402

HOJE = date(2026, 12, 10)
BASE = dict(beneficio="especial", sexo="m", nascimento="05/03/1970", tempo_anos="25", media_atual="4000")


def _run(motor="requerimento_beneficio", **d):
    return M.rodar(motor, d, HOJE)


def _txt(r):
    return " ".join(str(a.get("texto")) for a in r.get("achados", []))


# Motor: data exata pelo dia do aniversário
class TestDataAniversario:
    @pytest.mark.parametrize("ben", ["tempo", "idade", "especial"])
    def test_datas_dia_05(self, ben):
        r = _run(**{**BASE, "beneficio": ben, "tempo_especial_anos": "25"})
        datas = [l[1] for l in r["tabela"]["linhas"] if l[1] != "já cumpre"]
        assert datas, r["tabela"]
        assert all(re.match(r"05/\d\d/\d{4}$", x) for x in datas), datas
        assert all(g["data"] == "já cumpre" or g["data"].startswith("05/") for g in r["grafico"])

    def test_dia_31_fevereiro(self):
        r = _run(**{**BASE, "beneficio": "tempo", "nascimento": "31/01/1968"})
        for l in r["tabela"]["linhas"]:
            if l[1] != "já cumpre":
                d, m, y = map(int, l[1].split("/"))
                date(y, m, d)  # data válida (dia limitado ao fim do mês)


# Motor: grau 15/20/25, alerta de falta e limite ao total
class TestGrauEspecial:
    def _esp(self, r):
        return {l[0]: l for l in r["tabela"]["linhas"] if l[0].startswith("Especial")}

    def test_grau_muda_regras(self):
        out = {g: self._esp(_run(**{**BASE, "tempo_especial_anos": "16", "grau_especial": g})) for g in ("15", "20", "25")}
        print(out)
        assert out["15"] != out["25"], "grau 15 deve mudar as regras especiais"

    def test_alerta_faltam(self):
        r = _run(**{**BASE, "tempo_especial_anos": "18", "grau_especial": "25"})
        t = _txt(r)
        assert "Faltam 7 anos" in t and "completar os 25 anos" in t, t

    def test_alerta_grau_20(self):
        t = _txt(_run(**{**BASE, "tempo_especial_anos": "18", "grau_especial": "20"}))
        assert "Faltam 2 anos" in t and "completar os 20 anos" in t

    def test_sem_alerta_quando_completo(self):
        assert "Faltam" not in _txt(_run(**{**BASE, "tempo_especial_anos": "16", "grau_especial": "15"}))

    def test_esp_limitado_ao_total(self):
        a = _run(**{**BASE, "tempo_especial_anos": "40"})
        b = _run(**{**BASE, "tempo_especial_anos": "25"})
        assert a["tabela"] == b["tabela"]

    def test_grau_invalido_vira_25(self):
        assert _run(**{**BASE, "tempo_especial_anos": "18", "grau_especial": "99"})["tabela"] == _run(**{**BASE, "tempo_especial_anos": "18"})["tabela"]

    def test_ltcat(self):
        t = _txt(_run(**{**BASE, "tempo_especial_anos": "25"}))
        for k in ("engenheiro", "médico do trabalho", "80 dB", "90 dB", "85 dB", "NHO-01", "IBUTG", "NHO-06", "Tema 555", "Habitual e permanente"):
            assert k in t, k

    def test_ltcat_so_no_especial(self):
        assert "NHO-01" not in _txt(_run(**{**BASE, "beneficio": "tempo"}))

    def test_esquema_grau(self):
        c = {x["id"]: x for x in M.esquema("requerimento_beneficio")["campos"]}
        assert c["grau_especial"]["rotulo"] == "Tipo de risco (anos exigidos)"
        assert [o["v"] for o in c["grau_especial"]["opcoes"]] == ["25", "20", "15"]


# Motores novos: BPC e auxílio-acidente
class TestBPC:
    def test_idoso_renda_baixa(self):
        r = _run("bpc", tipo="idoso", nascimento="01/01/1955", pessoas="4", renda_familia="1000", cadunico="sim")
        t = _txt(r)
        assert "65 anos" in t and "1/4" in t and "13º" in t
        assert [a["nivel"] for a in r["achados"]][:2] == ["ok", "ok"]

    def test_meio_salario(self):
        mn = M.sm((2026, 12))
        r = _run("bpc", tipo="deficiencia", pessoas="2", renda_familia=str(mn * 0.8), cadunico="nao")
        t = _txt(r)
        assert "perícia" in t and "1/2" in t and "CRAS" in t

    def test_renda_alta_erro(self):
        r = _run("bpc", tipo="idoso", nascimento="01/01/1950", pessoas="1", renda_familia="5000", cadunico="sim")
        assert any(a["nivel"] == "erro" and "1/2" in a["texto"] for a in r["achados"])

    def test_idade_menor(self):
        r = _run("bpc", tipo="idoso", nascimento="01/01/1970", pessoas="1", renda_familia="0", cadunico="sim")
        assert r["achados"][0]["nivel"] == "erro"

    def test_tipo_obrigatorio(self):
        with pytest.raises(Exception):
            _run("bpc", pessoas="1", renda_familia="0")


class TestAuxilioAcidente:
    def test_empregado_com_sequela(self):
        r = _run("auxilio_acidente", categoria="empregado", sequela="sim", data_cessacao="10/03/2020", media_atual="3000")
        res = dict((x["rotulo"], x["valor"]) for x in r["resumo"])
        t = _txt(r)
        print(res)
        assert "1.500,00" in res["Valor"]
        assert res["Começa em"].startswith("11/03/2020")
        assert "5 anos" in t and "junto com o salário" in t

    def test_individual_sem_direito(self):
        r = _run("auxilio_acidente", categoria="individual", sequela="sim")
        assert r["achados"][0]["nivel"] == "erro"

    def test_sem_sequela(self):
        r = _run("auxilio_acidente", categoria="empregado", sequela="nao")
        assert any(a["nivel"] == "erro" and "sequela" in a["texto"].lower() for a in r["achados"])


# API: catálogo, motores pagos e PDF com a comparação
@pytest.fixture(scope="module")
def cli():
    subprocess.run([sys.executable, "/app/backend/tests/ui_setup_iter208.py", "up"], check=True)
    s = requests.Session()
    tok = s.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}).json()["session_token"]
    s.headers["Authorization"] = f"Bearer {tok}"
    s.rids = []
    for sl in ("bpc-loas", "auxilio-acidente", "requerimento-beneficio"):
        u = s.post(f"{BASE_URL}/api/servicos/{sl}/usar-ilimitado")
        assert u.status_code == 200, (sl, u.text)
    yield s
    from pymongo import MongoClient
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    print("rids apagados", db.motor_resultados.delete_many({"rid": {"$in": s.rids}}).deleted_count)
    subprocess.run([sys.executable, "/app/backend/tests/ui_setup_iter208.py", "down"], check=True)


class TestAPI:
    def test_catalogo(self):
        it = {i["slug"]: i for i in requests.get(f"{BASE_URL}/api/catalogo?perfil=consumidor").json()["itens"]}
        for sl in ("bpc-loas", "auxilio-acidente"):
            assert it[sl]["ato"] == "Pedir e recorrer"
            assert it[sl]["usa_ia"] is False and it[sl]["creditos_ia"] == 0

    def test_sem_credito(self, cli):
        from pymongo import MongoClient
        load_dotenv("/app/backend/.env")
        db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        uid = db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
        for sl in ("bpc-loas", "auxilio-acidente"):
            assert db.ilim_pf_usos.find_one({"user_id": uid, "slug": sl}, sort=[("at", -1)])["creditos"] == 0

    def test_esquemas(self, cli):
        for sl in ("bpc-loas", "auxilio-acidente"):
            r = cli.get(f"{BASE_URL}/api/motores/{sl}/esquema")
            assert r.status_code == 200 and r.json()["campos"], r.text

    def test_bpc_api(self, cli):
        r = cli.post(f"{BASE_URL}/api/motores/bpc-loas", json={"dados": {"tipo": "idoso", "nascimento": "01/01/1955", "pessoas": "3", "renda_familia": "600", "cadunico": "sim"}})
        assert r.status_code == 200, r.text
        cli.rids.append(r.json()["rid"])
        assert "BPC" in r.json()["titulo"]

    def test_acidente_api(self, cli):
        r = cli.post(f"{BASE_URL}/api/motores/auxilio-acidente", json={"dados": {"categoria": "empregado", "sequela": "sim", "media_atual": "3000"}})
        assert r.status_code == 200, r.text
        cli.rids.append(r.json()["rid"])

    def test_pdf_compare(self, cli):
        r = cli.post(f"{BASE_URL}/api/motores/requerimento-beneficio", json={"dados": {**BASE, "tempo_especial_anos": "18", "grau_especial": "25"}})
        assert r.status_code == 200, r.text
        j = r.json(); cli.rids.append(j["rid"])
        p = cli.get(f"{BASE_URL}/api/motores/resultado/{j['rid']}/pdf")
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        open("/tmp/iter217.pdf", "wb").write(p.content)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/iter217.pdf", "-"], capture_output=True, text=True).stdout
        flat = re.sub(r"\s+", " ", t)
        assert "Compare as regras" in flat and "Valor estimado em cada regra" in flat
        assert "chega antes" in flat and "maior valor" in flat
        for g in j["grafico"]:
            assert g["regra"] in flat, g["regra"]
        assert flat.count("por mês (") >= len(j["grafico"])
        assert "% da média" in flat
