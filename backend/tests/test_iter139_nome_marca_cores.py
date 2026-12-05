"""Iter139: (1) curadoria: recurso guiado cita Lei 8.213/Decreto 3.048/IN 128 e o texto do cliente sai sem código interno; (2) cores sugeridas com
contraste WCAG >= 4.5 contra branco; (3) dono corrige o nome do escritório (POST /office/marca {nome}); (4) duas exigências abertas; (5) regressão PIN.
Pré-requisito: python ui_setup_iter134.py setup. IA real. NÃO grava em db.base_aprovacoes. Restaura nome/cor/logo do escritório TEST_. Rode com -n 0."""
import io
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

S = json.load(open("/tmp/it133_ui.json"))
EST = {}
CRIADOS = {"pecas": [], "sub": None, "orig": None, "membro": None}
COD = re.compile(r"\b(?:AT|CF|PAR|RV|TR)-\d{2}\b|\bF-3\d\b|\(v\d+\)|a base registra|n[íi]vel de verifica[çc][ãa]o", re.I)
NOVO = "TEST_ Novo Nome"


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def contraste(c):
    lin = [(x / 255 / 12.92) if x / 255 <= 0.03928 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in (int(c[i:i + 2], 16) for i in (1, 3, 5))]
    return 1.05 / (0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] + 0.05)


def logo(rgb):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (200, 100), (255, 255, 255, 255))
    ImageDraw.Draw(im).rectangle([0, 0, 150, 100], fill=(*rgb, 255))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def pdf_texto(data):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    CRIADOS["orig"] = DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "name": 1, "brand_color": 1, "brand_logo_path": 1, "brand_cores_sugeridas": 1})
    sub = DB.subscriptions.find_one({"office_id": S["office_id"]}, {"_id": 0, "marca_propria": 1})
    CRIADOS["sub"] = "created" if sub is None else bool(sub.get("marca_propria"))
    DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"office_id": S["office_id"], "marca_propria": True}}, upsert=True)
    yield
    o = CRIADOS["orig"]
    DB.offices.update_one({"office_id": S["office_id"]}, {"$set": {k: o.get(k) for k in ("name", "brand_color", "brand_logo_path", "brand_cores_sugeridas")}})
    if CRIADOS["sub"] == "created":
        DB.subscriptions.delete_one({"office_id": S["office_id"]})
    else:
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"marca_propria": CRIADOS["sub"]}})
    for p in CRIADOS["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    if CRIADOS["membro"]:
        DB.office_members.delete_one({"office_id": S["office_id"], "user_id": CRIADOS["membro"]})
        DB.users.delete_one({"user_id": CRIADOS["membro"]})
        DB.user_sessions.delete_many({"user_id": CRIADOS["membro"]})


@pytest.fixture(scope="module")
def cli():
    return login(S["email"], "TEST_senha123")


@pytest.fixture(scope="module")
def esc():
    return login(S["o_email"], "TEST_senha123")


def _office_peca():
    if "opid" not in EST:
        base = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "exigencias": 0})
        pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"
        DB.pecas.insert_one({**base, "peca_id": pid, "user_id": S["o_uid"], "office_id": S["office_id"], "case_id": S["case_id"],
                             "validada": {"nome": "TEST_ adv", "por": S["o_uid"], "em": datetime.now(timezone.utc), "em_txt": "5 de dezembro de 2026", "versao": 1}})
        CRIADOS["pecas"].append(pid)
        EST["opid"] = pid
    return EST["opid"]


def _arquivo(h, fmt, pid=None, office=True):
    url = f"{BASE}/office/pecas/{pid or _office_peca()}/arquivo" if office else f"{BASE}/pecas/{pid}/arquivo"
    r = requests.get(url, params={"formato": fmt}, headers=h, timeout=60)
    assert r.status_code == 200, r.text[:300]
    return r.content


# --- Curadoria (HIGH da iter138)
class TestCuradoria:
    def test_teses_da_familia_recurso_guiado(self):
        code = "import asyncio, server; asyncio.run(server._base_recarregar()); print('N=%d' % len(server._bc.teses_da_familia(server._BASE,'recurso_guiado')[0]))"
        r = subprocess.run([sys.executable, "-c", code], cwd="/app/backend", capture_output=True, text=True, timeout=120)
        n = int(re.search(r"N=(\d+)", r.stdout).group(1))
        print("teses recurso_guiado", n)
        assert 25 <= n <= 35, n

    def test_recurso_cita_ato_aprovado_alem_portaria(self):
        p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1, "teses_usadas": 1})
        corpo = "\n".join(y for s in p["secoes"] for y in s["paragrafos"])
        EST["corpo"] = corpo
        assert re.search(r"8\.213|3\.048|Instru[çc][ãa]o Normativa.{0,30}128|\bIN\b.{0,20}128", corpo), corpo[-600:]

    def test_texto_cliente_sem_codigos(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/validar", json={"nome": "TEST_ It139 c", "aceite": True}, headers=cli, timeout=60)
        assert r.status_code in (200, 409), r.text
        t = pdf_texto(_arquivo(cli, "pdf", S["peca_id"], office=False))
        EST["cli_pdf"] = t
        achados = COD.findall(EST["corpo"] + "\n" + t)
        assert not achados, achados


# --- Cores sugeridas com contraste WCAG
class TestCores:
    @pytest.mark.parametrize("nome,rgb", [("amarelo", (250, 220, 20)), ("ciano", (20, 220, 230)), ("verde", (60, 200, 60)), ("laranja", (255, 150, 20))])
    def test_contraste(self, esc, nome, rgb):
        r = requests.post(f"{BASE}/office/marca/logo", files={"file": (f"TEST_{nome}.png", logo(rgb), "image/png")}, headers=esc, timeout=60)
        assert r.status_code == 200, r.text
        cs = r.json()["cores_sugeridas"]
        print(nome, cs, [round(contraste(c), 2) for c in cs])
        assert cs and all(contraste(c) >= 4.5 for c in cs), cs


# --- Nome do escritório
class TestNome:
    def test_dono_muda_nome(self, esc):
        r = requests.post(f"{BASE}/office/marca", json={"cor": "#1F5A8B"}, headers=esc, timeout=30)
        assert r.status_code == 200
        r = requests.post(f"{BASE}/office/marca", json={"nome": "  TEST_   Novo  Nome "}, headers=esc, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()
        assert g["nome"] == NOVO and g["cor"] == "#1F5A8B", g  # só {nome} não apaga a cor

    def test_so_cor_nao_apaga_nome(self, esc):
        assert requests.post(f"{BASE}/office/marca", json={"cor": "#8B3A2E"}, headers=esc, timeout=30).status_code == 200
        g = requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()
        assert g["nome"] == NOVO and g["cor"] == "#8B3A2E", g

    def test_pdf_docx_cabecalho_nome_novo(self, esc):
        t = pdf_texto(_arquivo(esc, "pdf"))
        assert NOVO in t[:300], t[:300]
        from docx import Document
        d = Document(io.BytesIO(_arquivo(esc, "docx")))
        assert NOVO in " ".join(p.text for p in d.sections[0].header.paragraphs)

    @pytest.mark.parametrize("nome", ["ab", "   ", " a b "])
    def test_nome_curto_422(self, esc, nome):
        r = requests.post(f"{BASE}/office/marca", json={"nome": nome}, headers=esc, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MA-01", r.text
        assert requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()["nome"] == NOVO

    def test_nome_longo_422(self, esc):
        assert requests.post(f"{BASE}/office/marca", json={"nome": "x" * 121}, headers=esc, timeout=30).status_code == 422

    def test_membro_nao_dono_403(self):
        email = f"test_it139m_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It139 membro", "phone": "11987654321", "accept_terms": True}, timeout=30)
        assert r.status_code == 200, r.text
        uid = DB.users.find_one({"email": email}, {"_id": 0, "user_id": 1})["user_id"]
        CRIADOS["membro"] = uid
        DB.office_members.insert_one({"office_id": S["office_id"], "user_id": uid, "email": email, "role": "advogado", "status": "ativo", "created_at": datetime.now(timezone.utc)})
        h = login(email, "TEST_senha123")
        r = requests.post(f"{BASE}/office/marca", json={"nome": "TEST_ Hack"}, headers=h, timeout=30)
        assert r.status_code == 403, r.text
        assert DB.offices.find_one({"office_id": S["office_id"]})["name"] != "TEST_ Hack"

    def test_peca_cliente_sem_marca(self, cli):
        t = EST.get("cli_pdf") or pdf_texto(_arquivo(cli, "pdf", S["peca_id"], office=False))
        assert NOVO not in t and "Escritorio 133" not in t


# --- Regressão PIN
class TestPin:
    def test_entrar_cpf_pin(self):
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": "998.569.829-01", "pin": "0482"}, timeout=30)
        assert r.status_code == 200 and r.json().get("session_token"), r.text[:300]

    def test_pin_errado(self):
        r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": "00000000191", "pin": "1111"}, timeout=30)
        assert r.status_code in (400, 401, 403), r.text[:200]
