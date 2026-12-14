# Iter274: tipo de cada vínculo (GET /api/tempo/quadro, PUT /api/tempo/tipo), cenários com/sem cada tipo, provas, regras da conferência e PDF.
import os
import subprocess
import json

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
SETUP = os.path.join(os.path.dirname(__file__), "ui_setup_iter274.py")


@pytest.fixture(scope="module")
def ctx():
    subprocess.run(["python", SETUP, "setup"], check=True)
    d = json.load(open("/tmp/ui274.json"))
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {d['tok']}", "Content-Type": "application/json"})
    d["s"] = s
    yield d
    subprocess.run(["python", SETUP, "cleanup"], check=True)


def _q(ctx):
    r = ctx["s"].get(f"{API}/tempo/quadro", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _regras(ctx):
    r = ctx["s"].get(f"{API}/conference/{ctx['cid']}/regras", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _nomes(rg):
    return [str(x.get("regra") or x.get("nome") or x.get("titulo") or json.dumps(x, ensure_ascii=False)[:80]) for x in (rg.get("regras_analise") or [])]


class TestTempoTipos:
    def test_01_quadro_estrutura_sugestoes(self, ctx):
        d = _q(ctx)
        ps = d["quadro"]["periodos"]
        assert len(ps) == 2
        for p in ps:
            for k in ("chave", "tipo", "contagem", "origem", "motivo", "fator", "simples", "convertido", "carencia", "prova"):
                assert k in p, k
        assert ps[0]["tipo"] == "comum" and ps[0]["origem"] == "sugerido" and ps[0]["prova"] is None
        assert ps[1]["tipo"] == "professor" and ps[1]["origem"] == "sugerido" and "educa" in ps[1]["motivo"].lower()
        assert ps[1]["prova"]["kind"] == "declaracao_magisterio" and ps[1]["prova"]["tem"] is False
        rot = [t["rotulo"] for t in d["quadro"]["totais"]]
        print("totais", rot)
        assert rot[0].startswith("Até a DER")
        assert any("16/12/1998" in r for r in rot) and any("28/11/1999" in r for r in rot) and any("13/11/2019" in r for r in rot)
        assert "Professor (magistério)" in rot
        assert [t["valor"] for t in d["tipos"]] == ["comum", "especial", "professor", "rural", "deficiente"]
        assert [t["rotulo"] for t in d["tipos"]] == ["Normal", "Especial", "Professor", "Rural", "Apos. Deficiente"]
        assert [p["tipo"] for p in d["provas"]] == ["professor"]
        cen = d["cenarios"]
        print("cenarios", [(c["rotulo"], c["situacao"], c["regra"], c["valor_centavos"], c["base"]) for c in cen])
        assert [c["rotulo"] for c in cen] == ["Com os tipos escolhidos", "Sem Professor (como Normal)"]
        for c in cen:
            assert isinstance(c["valor_centavos"], int) and isinstance(c["tempo"], list) and c["base"]
        ctx["chaves"] = [p["chave"] for p in ps]

    def test_02_regras_professor_inicial(self, ctx):
        rg = _regras(ctx)
        n = _nomes(rg)
        print("regras professor sugerido", n)
        assert any("Professor" in x for x in n)
        assert any("Professor" not in x for x in n), "regras gerais devem continuar"
        ctx["regras_ini"] = n

    def test_03_especial_25_fator(self, ctx):
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][0], "tipo": "especial", "grau": "25"}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        p = d["quadro"]["periodos"][0]
        assert p["tipo"] == "especial" and p["origem"] == "cliente" and p["fator"] == "1,40"
        assert p["convertido"] != p["simples"]
        assert any(t["rotulo"] == "Atividade especial" for t in d["quadro"]["totais"])
        rot = [c["rotulo"] for c in d["cenarios"]]
        print("cenarios", rot)
        assert rot == ["Com os tipos escolhidos", "Sem Especial (como Normal)", "Sem Professor (como Normal)", "Tudo como Normal"]
        assert {p["tipo"] for p in d["provas"]} == {"especial", "professor"}
        assert next(p for p in d["provas"] if p["tipo"] == "especial")["kind"] == "ppp"
        # persistência
        d2 = _q(ctx)
        assert d2["quadro"]["periodos"][0]["origem"] == "cliente" and d2["quadro"]["periodos"][0]["fator"] == "1,40"

    @pytest.mark.parametrize("grau,fator", [("20", "1,75"), ("15", "2,33")])
    def test_04_especial_graus_homem(self, ctx, grau, fator):
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][0], "tipo": "especial", "grau": grau}, timeout=60)
        assert r.status_code == 200
        assert r.json()["quadro"]["periodos"][0]["fator"] == fator

    def test_05_deficiente_grau(self, ctx):
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][0], "tipo": "deficiente", "grau": "moderada"}, timeout=60)
        assert r.status_code == 200
        p = r.json()["quadro"]["periodos"][0]
        assert p["tipo"] == "deficiente" and p["grau"] == "moderada" and p["fator"] == "1,00"
        assert "moderada" in p["contagem"]
        assert p["prova"]["kind"] == "laudo"

    def test_06_invalidos(self, ctx):
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": "1900-01-01|NAO EXISTE", "tipo": "comum"}, timeout=30)
        assert r.status_code == 404 and r.json()["detail"] == "vinculo_nao_encontrado"
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][0], "tipo": "xpto"}, timeout=30)
        assert r.status_code == 422
        r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][0], "tipo": "especial", "grau": "30"}, timeout=30)
        assert r.status_code == 422
        r = requests.get(f"{API}/tempo/quadro", timeout=30)
        assert r.status_code == 401

    def test_07_professor_todo_tempo_regras(self, ctx):
        for k in ctx["chaves"]:
            assert ctx["s"].put(f"{API}/tempo/tipo", json={"chave": k, "tipo": "professor"}, timeout=60).status_code == 200
        n = _nomes(_regras(ctx))
        print("regras todo professor", n)
        assert any("Professor" in x for x in n) and any("Professor" not in x for x in n)

    def test_08_tudo_normal_regras_mudam(self, ctx):
        for k in ctx["chaves"]:
            ctx["s"].put(f"{API}/tempo/tipo", json={"chave": k, "tipo": "comum"}, timeout=60)
        d = _q(ctx)
        assert d["cenarios"] == [] and d["provas"] == []
        n = _nomes(_regras(ctx))
        print("regras tudo normal", n)
        assert not any(x.startswith("Professor") for x in n)

    def test_09_pdf_conferencia(self, ctx):
        ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][1], "tipo": "professor"}, timeout=60)
        r = ctx["s"].get(f"{API}/conference/{ctx['cid']}/pdf", timeout=120)
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        open("/tmp/conf274.pdf", "wb").write(r.content)
        txt = subprocess.run(["pdftotext", "/tmp/conf274.pdf", "-"], capture_output=True, text=True).stdout
        assert "Tempo de contribuição: períodos calculados" in txt or "períodos calculados" in txt.lower(), txt[:500]
