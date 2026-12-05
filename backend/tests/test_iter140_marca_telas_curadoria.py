"""Iter140: (1) curadoria com 16 atos citáveis (AT-07/08/09/11 aprovados na planilha); recurso guiado gerado agora sem códigos internos;
(2) marca do escritório nas telas do cliente: GET /app/casos/meu/transferencias traz marca; sem taxa -> null;
(3) versão final devolvida (POST /office/pecas/{id}/revisar com transf_id) -> GET /pecas traz marca_escritorio; PDF/DOCX com nome do escritório;
peça própria do cliente sem marca. Pré-requisito: python ui_setup_iter134.py setup. NÃO grava em db.base_aprovacoes nem na planilha. Rode com -n 0.
Restaura subscription/cor/logo do escritório TEST_ e apaga as transferências/peças criadas (por id)."""
import io
import json
import os
import re
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

S = json.load(open("/tmp/it133_ui.json"))
EST = {}
CRIADOS = {"transf": [], "pecas": [], "sub": None, "orig": None}
COD = re.compile(r"\b(?:AT|CF|PAR|RV|TR)-\d{2}\b|\bF-3\d\b|\(v\d+\)|a base registra|n[íi]vel de verifica[çc][ãa]o", re.I)


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def png(rgb=(31, 90, 139)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (300, 120), (*rgb, 255)).save(b, "PNG")
    return b.getvalue()


def pdf_texto(data):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def docx_texto(data):
    from docx import Document
    d = Document(io.BytesIO(data))
    return " ".join(p.text for s in d.sections for p in s.header.paragraphs) + "\n" + "\n".join(p.text for p in d.paragraphs)


def validar(h, pid):
    r = requests.post(f"{BASE}/pecas/{pid}/validar", json={"nome": "TEST_ It140", "aceite": True}, headers=h, timeout=60)
    assert r.status_code in (200, 409), r.text[:300]


def set_taxa(v):
    DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"office_id": S["office_id"], "marca_propria": v}}, upsert=True)


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    CRIADOS["orig"] = DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "name": 1, "brand_color": 1, "brand_logo_path": 1, "brand_cores_sugeridas": 1})
    sub = DB.subscriptions.find_one({"office_id": S["office_id"]}, {"_id": 0, "marca_propria": 1})
    CRIADOS["sub"] = "created" if sub is None else bool(sub.get("marca_propria"))
    set_taxa(True)
    yield
    o = CRIADOS["orig"]
    DB.offices.update_one({"office_id": S["office_id"]}, {"$set": {k: o.get(k) for k in ("name", "brand_color", "brand_logo_path", "brand_cores_sugeridas")}})
    if CRIADOS["sub"] == "created":
        DB.subscriptions.delete_one({"office_id": S["office_id"]})
    else:
        set_taxa(CRIADOS["sub"])
    if os.environ.get("KEEP_UI") != "1":
        for t in CRIADOS["transf"]:
            DB.transferencias.delete_one({"transf_id": t})
        for p in CRIADOS["pecas"]:
            DB.pecas.delete_one({"peca_id": p})
    else:
        json.dump(CRIADOS, open("/tmp/it140_criados.json", "w"))


@pytest.fixture(scope="module")
def cli():
    return login(S["email"], "TEST_senha123")


@pytest.fixture(scope="module")
def esc():
    return login(S["o_email"], "TEST_senha123")


@pytest.fixture(scope="module")
def adm():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


# --- Curadoria: 16 atos citáveis
class TestCuradoria:
    def test_saude_16_citaveis(self, adm):
        s = requests.get(f"{BASE}/admin/base-curada/saude", headers=adm, timeout=60).json()
        assert s["contagem"]["atos_citaveis"] == 16, s["contagem"]

    def test_propostas_novos_atos_aprovados(self, adm):
        p = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=60).json()
        est = {x["codigo"]: x["estado"] for x in p["itens"] if x["tipo"] == "ato"}
        assert all(est.get(c) == "aprovada" for c in ("AT-07", "AT-08", "AT-09", "AT-11")), est
        assert p["atos_citaveis"] == 16

    def test_recurso_novo_sem_codigos_e_cita_crps(self):
        p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1, "teses_usadas": 1})
        corpo = "\n".join(y for s in p["secoes"] for y in s["paragrafos"])
        print("CRPS citado:", bool(re.search(r"CRPS|Conselho de Recursos", corpo)), "| IN 1/2022:", bool(re.search(r"1/2022", corpo)))
        print("teses_usadas", p.get("teses_usadas"))
        assert not COD.findall(corpo), COD.findall(corpo)
        assert re.search(r"8\.213|3\.048|128|CRPS|Conselho de Recursos", corpo)


# --- Marca nas telas do cliente
class TestMarcaTransf:
    def test_criar_e_vincular(self, cli, esc):
        r = requests.post(f"{BASE}/office/marca", json={"cor": "#1F5A8B"}, headers=esc, timeout=30)
        assert r.status_code == 200, r.text
        r = requests.post(f"{BASE}/office/marca/logo", files={"file": ("TEST_logo.png", png(), "image/png")}, headers=esc, timeout=60)
        assert r.status_code == 200, r.text
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio", "documentos"], "consentimento": True}, headers=cli, timeout=30)
        assert r.status_code == 200, r.text
        EST["tid"], cod = r.json()["transf_id"], r.json()["codigo"]
        CRIADOS["transf"].append(EST["tid"])
        # antes de vincular: sem escritório -> sem marca
        lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=cli, timeout=30).json()
        assert next(x for x in lst if x["transf_id"] == EST["tid"])["marca"] is None
        r = requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": cod}, headers=esc, timeout=30)
        assert r.status_code == 200, r.text

    def test_lista_traz_marca(self, cli):
        lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=cli, timeout=60).json()
        m = next(x for x in lst if x["transf_id"] == EST["tid"])["marca"]
        assert m and m["office_id"] == S["office_id"] and m["cor"] == "#1F5A8B" and m["nome"] == CRIADOS["orig"]["name"], m
        assert m["logo"] and m["logo"].startswith("data:image/png;base64,"), str(m)[:120]
        import base64
        from PIL import Image
        im = Image.open(io.BytesIO(base64.b64decode(m["logo"].split(",", 1)[1])))
        assert max(im.size) <= 160, im.size

    def test_sem_taxa_marca_null(self, cli):
        set_taxa(False)
        try:
            lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=cli, timeout=30).json()
            assert next(x for x in lst if x["transf_id"] == EST["tid"])["marca"] is None
        finally:
            set_taxa(True)


# --- Versão final devolvida pelo escritório
class TestVersaoFinal:
    def test_revisar_peca_ja_emitida_pelo_cliente(self, cli, esc):
        """Fluxo comum: cliente emite (para baixar) e depois leva ao advogado. O advogado precisa conseguir devolver a versão final."""
        validar(cli, S["peca_id"])
        p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1})
        r = requests.post(f"{BASE}/office/pecas/{S['peca_id']}/revisar", json={"secoes": [{"titulo": s["titulo"], "paragrafos": s["paragrafos"]} for s in p["secoes"]],
                          "pendencias": [], "transf_id": EST["tid"], "enviar_cliente": True}, headers=esc, timeout=60)
        if r.status_code == 200 and r.json().get("enviada_ao_cliente"):
            CRIADOS["pecas"].append(r.json()["enviada_ao_cliente"]["peca_id"])
        assert r.status_code == 200, r.text[:300]

    def test_revisar_e_enviar(self, esc):
        DB.pecas.update_one({"peca_id": S["peca_id"]}, {"$unset": {"validada": 1}})  # peça TEST_ (ainda não emitida) para o fluxo principal
        p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1, "pendencias": 1})
        secoes = [{"titulo": s["titulo"], "paragrafos": s["paragrafos"]} for s in p["secoes"]]
        r = requests.post(f"{BASE}/office/pecas/{S['peca_id']}/revisar", json={"secoes": secoes, "pendencias": [], "transf_id": EST["tid"], "enviar_cliente": True},
                          headers=esc, timeout=60)
        assert r.status_code == 200, r.text[:400]
        env = r.json()["enviada_ao_cliente"]
        assert env and env["final"] is True, r.text[:300]
        EST["final"] = env["peca_id"]
        CRIADOS["pecas"].append(env["peca_id"])

    def test_pecas_cliente_marca(self, cli):
        lst = requests.get(f"{BASE}/pecas", headers=cli, timeout=60).json()
        f = next(x for x in lst if x["peca_id"] == EST["final"])
        assert f["marca_escritorio"] and f["marca_escritorio"]["nome"] == CRIADOS["orig"]["name"] and f["marca_escritorio"]["logo"].startswith("data:image/png"), str(f.get("marca_escritorio"))[:200]
        o = next(x for x in lst if x["peca_id"] == S["peca_id"])
        assert o["marca_escritorio"] is None

    def test_pdf_docx_final_com_marca(self, cli):
        nome = CRIADOS["orig"]["name"]
        validar(cli, EST["final"])
        t = pdf_texto(requests.get(f"{BASE}/pecas/{EST['final']}/arquivo", params={"formato": "pdf"}, headers=cli, timeout=60).content)
        assert nome in t[:400], t[:400]
        d = docx_texto(requests.get(f"{BASE}/pecas/{EST['final']}/arquivo", params={"formato": "docx"}, headers=cli, timeout=60).content)
        assert nome in d[:600], d[:600]
        from docx import Document
        doc = Document(io.BytesIO(requests.get(f"{BASE}/pecas/{EST['final']}/arquivo", params={"formato": "docx"}, headers=cli, timeout=60).content))
        assert any(r._element.xpath(".//*[local-name()='blip']") for p in doc.sections[0].header.paragraphs for r in p.runs), "logo ausente no cabeçalho DOCX"

    def test_peca_propria_sem_marca(self, cli):
        validar(cli, S["peca_id"])
        t = pdf_texto(requests.get(f"{BASE}/pecas/{S['peca_id']}/arquivo", params={"formato": "pdf"}, headers=cli, timeout=60).content)
        assert CRIADOS["orig"]["name"] not in t

    def test_sem_taxa_final_sem_marca(self, cli):
        set_taxa(False)
        try:
            lst = requests.get(f"{BASE}/pecas", headers=cli, timeout=60).json()
            assert next(x for x in lst if x["peca_id"] == EST["final"])["marca_escritorio"] is None
            t = pdf_texto(requests.get(f"{BASE}/pecas/{EST['final']}/arquivo", params={"formato": "pdf"}, headers=cli, timeout=60).content)
            assert CRIADOS["orig"]["name"] not in t[:300], t[:300]
        finally:
            set_taxa(True)

    def test_outro_cliente_nao_ve_final(self):
        h = login("teste@inssfacil.com", "teste123")
        assert requests.get(f"{BASE}/pecas/{EST['final']}/arquivo", params={"formato": "pdf"}, headers=h, timeout=30).status_code in (403, 404)


# --- Revogação: marca continua com legenda "cuida do seu caso"?
class TestRevogada:
    def test_revogada_marca(self, cli):
        if os.environ.get("KEEP_UI") == "1":
            pytest.skip("UI precisa da transferência vinculada")
        assert requests.delete(f"{BASE}/app/casos/meu/transferencia/{EST['tid']}", headers=cli, timeout=30).status_code == 200
        lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=cli, timeout=30).json()
        x = next(x for x in lst if x["transf_id"] == EST["tid"])
        print("revogada -> marca:", bool(x["marca"]))
        assert x["status"] == "revogada" and x["marca"] is None, "transferência revogada continua com marca (tela diz 'Escritório que cuida do seu caso')"
