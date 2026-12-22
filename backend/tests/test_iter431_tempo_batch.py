# iter431: data-base, auxílio-doença intercalado (art. 55, II), PDF do tempo, questionário PPP, regra da média, SalarioIn tolerante, ler?forcar, leituras por crédito, CTPS categoria
import os
import sys
import uuid
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
CPF_TEST = "11144477735"


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    assert r.status_code == 200, r.text
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30)
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i431 Joao", "cpf": CPF_TEST}, timeout=30)
    assert cli.status_code == 200, cli.text
    cli_id = cli.json()["client_id"]
    cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli_id, "title": "TEST_i431 Aposentadoria"}, timeout=30)
    assert cs.status_code == 200, cs.text
    out = {"H": H, "cli": cli_id, "caso": cs.json()["case_id"], "docs": []}
    yield out
    if out["docs"]:
        _db.office_client_docs.delete_many({"doc_id": {"$in": out["docs"]}})
    requests.delete(f"{API}/office/cases/{out['caso']}", headers=H, timeout=30)
    for col in ("casos_periodos", "casos_salarios"):  # apagar o caso não leva junto o tempo/salários
        _db[col].delete_many({"chave": "o:of_demo_escritorio", "caso_id": out["caso"]})
    requests.delete(f"{API}/office/clients/{cli_id}", headers=H, timeout=30)


def _put_per(c, periodos, nasc="1965-03-10"):
    r = requests.put(f"{API}/casos/{c['caso']}/periodos", headers=c["H"], timeout=60, json={
        "modo": "periodos", "tempo_direto_dias": 0, "nascimento": nasc, "sexo": "M", "deficiencia_alvo": "", "periodos": periodos})
    assert r.status_code == 200, r.text
    return r.json()


PER_AUX = [
    {"pid": "a1", "inicio": "1985-01-01", "fim": "2000-12-31", "empresa": "TEST Comum A", "tipo": "comum"},
    {"pid": "a2", "inicio": "2001-01-01", "fim": "2002-12-31", "empresa": "31 - AUXILIO DOENCA PREVIDENCIARIO", "tipo": "comum"},
    {"pid": "a3", "inicio": "2003-01-01", "fim": "2010-12-31", "empresa": "TEST Comum B", "tipo": "comum"},
    {"pid": "a4", "inicio": "2011-01-01", "fim": "2015-12-31", "empresa": "91 - AUXILIO DOENCA POR ACIDENTE", "tipo": "comum"},
]


class TestBeneficioIntercalado:
    def test_aux_doenca_intercalado(self, ctx):
        d = _put_per(ctx, PER_AUX)
        g = requests.get(f"{API}/casos/{ctx['caso']}/periodos", headers=ctx["H"], timeout=60).json()
        res = g["resumo"]
        # 1985-2010 contíguo = 26 anos (~9496 dias); 2011-2015 (1826 d) não pode contar
        dias = res["tempo"]["dias"]
        exp = (date(2010, 12, 31) - date(1985, 1, 1)).days + 1
        print("dias", dias, "esperado", exp, "avisos", res.get("avisos"))
        assert abs(dias - exp) <= 2, f"tempo {dias} != {exp}"
        assert res["carencia"]["meses"] == 26 * 12
        av = " ".join(res.get("avisos") or [])
        assert "55, II" in av and "91 - AUXILIO DOENCA POR ACIDENTE" in av and "falta contribuição depois" in av
        assert "31 - AUXILIO DOENCA PREVIDENCIARIO" in av and "contado" in av


    def test_aux_doenca_sobreposto_ao_vinculo(self, ctx):
        # CNIS real: o vínculo segue aberto quando começa o auxílio; há contribuição antes e depois -> deve contar (art. 55, II)
        d = _put_per(ctx, [{"pid": "x1", "inicio": "1990-01-01", "fim": "2001-06-30", "empresa": "TEST A", "tipo": "comum"},
                           {"pid": "x2", "inicio": "2001-01-01", "fim": "2002-12-31", "empresa": "31 - AUXILIO DOENCA PREVIDENCIARIO", "tipo": "comum"},
                           {"pid": "x3", "inicio": "2003-01-01", "fim": "2010-12-31", "empresa": "TEST B", "tipo": "comum"}])
        exp = (date(2010, 12, 31) - date(1990, 1, 1)).days + 1
        assert abs(d["resumo"]["tempo"]["dias"] - exp) <= 2, (d["resumo"]["tempo"]["dias"], exp, d["resumo"]["avisos"])


class TestDataBase:
    def test_data_base_limita(self, ctx):
        _put_per(ctx, [{"pid": "b1", "inicio": "1990-01-01", "fim": "2020-12-31", "empresa": "TEST X", "tipo": "comum"}])
        r = requests.put(f"{API}/casos/{ctx['caso']}/periodos/data-base", headers=ctx["H"], json={"data_base": "2000-12-31"}, timeout=60)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/casos/{ctx['caso']}/periodos", headers=ctx["H"], timeout=60).json()
        assert g["data_base"] == "2000-12-31" and g["resumo"]["data_base"] == "2000-12-31"
        exp = (date(2000, 12, 31) - date(1990, 1, 1)).days + 1
        assert abs(g["resumo"]["tempo"]["dias"] - exp) <= 2, g["resumo"]["tempo"]
        assert g["resumo"]["idade"]["anos"] == 35  # nasc 1965-03-10 at 2000-12-31

    def test_data_base_futura_422(self, ctx):
        fut = (date.today() + timedelta(days=30)).isoformat()
        r = requests.put(f"{API}/casos/{ctx['caso']}/periodos/data-base", headers=ctx["H"], json={"data_base": fut}, timeout=30)
        assert r.status_code == 422, r.text

    def test_data_base_invalida_422(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['caso']}/periodos/data-base", headers=ctx["H"], json={"data_base": "2020-02-31"}, timeout=30)
        assert r.status_code == 422

    def test_data_base_limpa(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['caso']}/periodos/data-base", headers=ctx["H"], json={"data_base": ""}, timeout=60)
        assert r.status_code == 200
        g = r.json()
        assert g["data_base"] == "" and g["resumo"]["data_base"] == ""
        exp = (date(2020, 12, 31) - date(1990, 1, 1)).days + 1
        assert abs(g["resumo"]["tempo"]["dias"] - exp) <= 2


class TestPdf:
    def test_pdf(self, ctx):
        _put_per(ctx, PER_AUX)
        r = requests.post(f"{API}/casos/{ctx['caso']}/periodos/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200, r.text
        p = requests.get(f"{BASE_URL}{r.json()['url']}", timeout=90)
        assert p.status_code == 200, p.text[:300]
        assert p.headers["content-type"].startswith("application/pdf")
        open("/tmp/iter431_tempo.pdf", "wb").write(p.content)
        assert p.content[:4] == b"%PDF"

    def test_pdf_ticket_invalido(self):
        r = requests.get(f"{API}/periodos/pdf/abc", timeout=30)
        assert r.status_code == 401


class TestPppQuest:
    def test_questionario(self, ctx):
        did = f"TEST_i431_{uuid.uuid4().hex[:8]}"
        ctx["docs"].append(did)
        _db.office_client_docs.insert_one({"doc_id": did, "office_id": "of_demo_escritorio", "client_id": ctx["cli"], "kind": "ppp", "filename": "TEST_ppp.pdf",
                                           "deleted_at": None, "created_at": datetime.now(timezone.utc),
                                           "leitura_tempo": {"empregador": "TEST Metal", "periodos": [{"inicio": "1995-01-01", "fim": "2000-12-31", "funcao": "Soldador",
                                                                                                     "atividades": "Solda", "agentes": ["ruído 80 dB"], "especial": False}]}})
        g = requests.get(f"{API}/casos/{ctx['caso']}/ppp-questionario", headers=ctx["H"], timeout=30)
        assert g.status_code == 200, g.text
        d = g.json()
        assert len(d["perguntas"]) == 5
        v = [x for x in d["vinculos"] if x["id"].startswith(did)]
        assert v and v[0]["funcao"] == "Soldador"
        vid = v[0]["id"]
        p = requests.post(f"{API}/casos/{ctx['caso']}/ppp-questionario", headers=ctx["H"], timeout=30,
                          json={"respostas": {vid: {"atividades": "nao", "agente_omitido": "sim", "empresa_ativa": "nao", "lixo": "x"}}})
        assert p.status_code == 200, p.text
        s = p.json()["sugestoes"]
        assert s and s[0]["nivel"] == "alerta" and "judicial" in s[0]["texto"]
        g2 = requests.get(f"{API}/casos/{ctx['caso']}/ppp-questionario", headers=ctx["H"], timeout=30).json()
        assert g2["respostas"][vid] == {"atividades": "nao", "agente_omitido": "sim", "empresa_ativa": "nao"}

    def test_ler_forcar_prejudica(self, ctx):
        did = f"TEST_i431_{uuid.uuid4().hex[:8]}"
        ctx["docs"].append(did)
        _db.office_client_docs.insert_one({"doc_id": did, "office_id": "of_demo_escritorio", "client_id": ctx["cli"], "kind": "ppp", "filename": "TEST_ppp2.pdf",
                                           "deleted_at": None, "created_at": datetime.now(timezone.utc),
                                           "leitura_tempo": {"empregador": "TEST Beta", "prejudica_motivo": "PPP diz exposição abaixo do limite.", "periodos": []}})
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{did}/ler", headers=ctx["H"], timeout=60)
        assert r.status_code == 200, r.text
        assert r.json().get("nao_recomendado") and "Recomendamos não utilizar" in r.json()["resumo"]
        r2 = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{did}/ler?forcar=true", headers=ctx["H"], timeout=60)
        assert r2.status_code == 200, r2.text
        assert not r2.json().get("nao_recomendado")


class TestSalarios:
    def test_regra_sem_itens(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['caso']}/salarios/regra", headers=ctx["H"], json={"regra": "direito_adquirido"}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json().get("regra") == "direito_adquirido", {k: r.json().get(k) for k in ("regra", "regra_manual")}
        r2 = requests.put(f"{API}/casos/{ctx['caso']}/salarios/regra", headers=ctx["H"], json={"regra": "xx"}, timeout=30)
        assert r2.status_code == 422

    def test_itens_tolerantes(self, ctx):
        itens = [{"sid": "s1", "competencia": "01/2010", "valor": 2500.5, "empresa": "TEST " + "E" * 200, "pagina": 3, "origem": "documento"},
                 {"sid": "s2", "competencia": "02/2010", "valor": None, "empresa": None, "pagina": "12345678901234567", "origem": "ia"}]
        r = requests.put(f"{API}/casos/{ctx['caso']}/salarios", headers=ctx["H"], json={"itens": itens, "regra": "direito_adquirido"}, timeout=60)  # o app sempre envia a regra atual
        assert r.status_code == 200, r.text[:400]
        g = requests.get(f"{API}/casos/{ctx['caso']}/salarios", headers=ctx["H"], timeout=60).json()
        its = {i["sid"]: i for i in g.get("itens") or []}
        assert len(its["s1"]["empresa"]) <= 160 and its["s1"]["pagina"] == "3"
        assert g.get("regra") == "direito_adquirido", "regra manual perdida após salvar itens"


class TestLeituras:
    def test_por_credito(self, ctx):
        r = requests.get(f"{API}/espaco/leituras", headers=ctx["H"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        print(d)
        n = d.get("por_credito") or (d.get("saldo") or {}).get("por_credito")
        assert isinstance(n, int) and 1 <= n <= 200


class TestCtpsUnit:
    def test_ctps_categoria(self):
        sys.path.insert(0, "/app/backend")
        import server
        per = {"periodos": []}
        novo, msgs = server._tempo_aplicar(per, "ctps", {"vinculos": [{"empregador": "Viação X", "cargo": "Motorista de ônibus", "inicio": "01/01/1990", "fim": "31/12/2000"}]})
        ps = novo.get("periodos") if isinstance(novo, dict) else novo
        print(ps, msgs)
        esp = [p for p in ps if p.get("tipo") == "especial"]
        com = [p for p in ps if p.get("tipo") != "especial"]
        assert esp and str(esp[0].get("grau") or "25") == "25" and esp[0]["fim"] == "1995-04-28" and esp[0]["inicio"] == "1990-01-01"
        assert com and com[0]["inicio"] == "1995-04-29" and com[0]["fim"] == "2000-12-31"


class TestPdfCpfDoCnis:
    def test_pdf_cpf_cnis(self, ctx):
        import subprocess
        _db.office_client_cnis.insert_one({"office_id": "of_demo_escritorio", "client_id": ctx["cli"], "TEST_i431": True,
                                           "leitura": {"cpf": "111.444.777-35", "nascimento": "10/03/1965", "vinculos": []}})
        try:
            r = requests.post(f"{API}/casos/{ctx['caso']}/periodos/relatorio-link", headers=ctx["H"], timeout=30)
            p = requests.get(f"{BASE_URL}{r.json()['url']}", timeout=90)
            assert p.status_code == 200
            open("/tmp/iter431_cpf.pdf", "wb").write(p.content)
            txt = subprocess.run(["pdftotext", "/tmp/iter431_cpf.pdf", "-"], capture_output=True, text=True).stdout
            assert "TEST_i431 Joao" in txt
            assert "111.444.777-35" in txt or "11144477735" in txt, txt[:600]
            assert "Legal Design" not in txt and "CONCLUSÃO E RECOMENDAÇÕES" in txt.upper()
        finally:
            _db.office_client_cnis.delete_one({"office_id": "of_demo_escritorio", "client_id": ctx["cli"], "TEST_i431": True})
