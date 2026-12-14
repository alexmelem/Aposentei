# Iter275: reteste dos bugs da iter274 (especial 15/20 sem esvaziar regras, grau usado, professor+especial, volta à sugestão, cache de PDF, provas e rótulos)
import os
import subprocess
import json
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
SETUP = os.path.join(os.path.dirname(__file__), "ui_setup_iter274.py")
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


@pytest.fixture(scope="module")
def ctx():
    subprocess.run(["python", SETUP, "setup"], check=True)
    d = json.load(open("/tmp/ui274.json"))
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {d['tok']}", "Content-Type": "application/json"})
    d["s"] = s
    d["chaves"] = [p["chave"] for p in s.get(f"{API}/tempo/quadro", timeout=60).json()["quadro"]["periodos"]]
    yield d
    subprocess.run(["python", SETUP, "cleanup"], check=True)


def put(ctx, i, tipo, **kw):
    r = ctx["s"].put(f"{API}/tempo/tipo", json={"chave": ctx["chaves"][i], "tipo": tipo, **kw}, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def nomes(ctx):
    r = ctx["s"].get(f"{API}/conference/{ctx['cid']}/regras", timeout=60)
    assert r.status_code == 200, r.text
    return [str(x.get("regra") or x.get("nome") or x.get("titulo") or "") for x in (r.json().get("regras_analise") or [])]


def pdf_txt(ctx, path):
    r = ctx["s"].get(f"{API}{path}", timeout=180)
    assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200]
    open("/tmp/p275.pdf", "wb").write(r.content)
    return subprocess.run(["pdftotext", "/tmp/p275.pdf", "-"], capture_output=True, text=True).stdout


class TestReteste274:
    @pytest.mark.parametrize("grau", ["15", "20"])
    def test_01_especial_curto_nao_esvazia(self, ctx, grau):
        put(ctx, 0, "especial", grau=grau)
        n = nomes(ctx)
        print(grau, n)
        assert n, f"regras vazias com especial {grau}"

    @pytest.mark.parametrize("grau", ["15", "20"])
    def test_02_especial_longo_todo_periodo(self, ctx, grau):
        put(ctx, 0, "especial", grau=grau)
        put(ctx, 1, "especial", grau=grau)
        n = nomes(ctx)
        print("longo", grau, n)
        assert n, f"regras vazias com tudo especial {grau}"
        assert any(f"{grau} anos" in x.lower() for x in n), f"regra especial de {grau} anos ausente: {n}"

    def test_03_deficiente_grave(self, ctx):
        put(ctx, 0, "deficiente", grau="grave")
        d = put(ctx, 1, "deficiente", grau="grave")
        assert d["quadro"].get("grau_deficiencia") == "grave", d["quadro"].get("grau_deficiencia")
        n = nomes(ctx)
        print("deficiente grave", n)
        assert n
        assert any("grave" in x.lower() or "defici" in x.lower() for x in n), n

    def test_04_professor_mais_especial_cenarios_diferem(self, ctx):
        put(ctx, 0, "especial", grau="15")
        d = put(ctx, 1, "professor")
        assert d["quadro"].get("categoria_principal") == "professor", d["quadro"].get("categoria_principal")
        cen = {c["rotulo"]: c for c in d["cenarios"]}
        print({k: (c["situacao"], c["regra"], c["valor_centavos"], c["tempo"]) for k, c in cen.items()})
        a, b = cen["Com os tipos escolhidos"], cen["Sem Especial (como Normal)"]
        assert (a["situacao"], a["regra"], a["valor_centavos"], a["tempo"]) != (b["situacao"], b["regra"], b["valor_centavos"], b["tempo"])
        assert nomes(ctx)

    def test_05_volta_sugestao(self, ctx):
        put(ctx, 1, "rural")
        d = put(ctx, 1, "rural", sugestao=True)
        p = d["quadro"]["periodos"][1]
        assert p["origem"] == "sugerido" and p["tipo"] == "professor", p
        p2 = ctx["s"].get(f"{API}/tempo/quadro", timeout=60).json()["quadro"]["periodos"][1]
        assert p2["origem"] == "sugerido" and p2["tipo"] == "professor"

    def test_06_provas_kinds(self, ctx):
        k = {}
        for t, g in (("rural", None), ("deficiente", "leve"), ("especial", "25"), ("professor", None)):
            d = put(ctx, 0, t, **({"grau": g} if g else {}))
            k[t] = d["quadro"]["periodos"][0]["prova"]["kind"]
        assert k == {"rural": "autodeclaracao_rural", "deficiente": "laudo", "especial": "ppp", "professor": "declaracao_magisterio"}, k

    def test_07_gerado_nao_conta_ltcat_conta(self, ctx):
        put(ctx, 0, "especial", grau="25")
        uid = ctx["uid"]
        db.documents.insert_one({"doc_id": "TEST_d_" + uuid.uuid4().hex[:6], "user_id": uid, "kind": "declaracao_magisterio", "generated": True, "created_at": datetime.now(timezone.utc)})
        d = ctx["s"].get(f"{API}/tempo/quadro", timeout=60).json()
        pv = {p["tipo"]: p["tem"] for p in d["provas"]}
        assert pv.get("professor") is False, pv
        db.documents.insert_one({"doc_id": "TEST_d_" + uuid.uuid4().hex[:6], "user_id": uid, "kind": "ltcat", "created_at": datetime.now(timezone.utc)})
        d = ctx["s"].get(f"{API}/tempo/quadro", timeout=60).json()
        pv = {p["tipo"]: p["tem"] for p in d["provas"]}
        assert pv.get("especial") is True, pv

    def test_08_pdf_cache_e_rotulos(self, ctx):
        put(ctx, 0, "comum")
        put(ctx, 1, "professor")
        t1 = pdf_txt(ctx, f"/conference/{ctx['cid']}/pdf")
        put(ctx, 0, "especial", grau="25")
        t2 = pdf_txt(ctx, f"/conference/{ctx['cid']}/pdf")
        assert t1 != t2, "PDF não mudou após troca de tipo (cache)"
        assert "Especial" in t2 and "1,40" in t2, "PDF novo não mostra especial/fator"
        assert "períodos calculados" in t2.lower()
        print("Comum" in t2, "Magistério" in t2)
        assert "Comum" not in t2.split("períodos calculados")[1][:3000], "rótulo antigo 'Comum' no PDF"

    def test_09_parecer_pdf_completo(self, ctx):
        t = pdf_txt(ctx, f"/conference/{ctx['cid']}/parecer?formato=pdf")
        print(len(t))
        assert "períodos calculados" in t.lower() or "tempo de contribui" in t.lower()
