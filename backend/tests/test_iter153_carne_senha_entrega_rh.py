"""Iter153: leitura do carnê (PDF escaneado página por página), senha esquecida com código do e-mail e entrega da carta assinada ao RH.
Só contas TEST criadas aqui (apagadas por id). Rode com -n 0 (IA real na leitura)."""
import hashlib
import hmac
import io
import os
import random
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend/tests")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
JWT = os.environ["JWT_SECRET"]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "pedidos": [], "docs": [], "ppp": [], "entregas": [], "resets": []}
E = {}


def reset_hash(c):  # igual a server._pin_reset_hash
    return hashlib.sha256(f"pinreset:{JWT}:{c}".encode()).hexdigest()


def entrega_k(eid):  # igual a server._entrega_k
    return hmac.new(JWT.encode(), f"carta:{eid}".encode(), hashlib.sha256).hexdigest()[:32]


def cpf_valido():
    while True:
        d = [random.randint(0, 9) for _ in range(9)]
        for n in (9, 10):
            d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
        s = "".join(map(str, d))
        if s != s[0] * 11 and not DB.users.find_one({"cpf": s}):
            return s


def criar_conta(nome, email=None):
    """Conta TEST por /auth/signup (criar-conta por CPF tem limite de 10/h por IP); CPF gravado direto na conta TEST."""
    cpf = cpf_valido()
    email = email or f"test_it153_{nome}_{SUF}@exemplo.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST It153 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    DB.users.update_one({"user_id": j["user"]["user_id"]}, {"$set": {"cpf": cpf}})
    return {"uid": j["user"]["user_id"], "cpf": cpf, "h": {"Authorization": f"Bearer {j['session_token']}"}}


def plantar_codigo(uid, codigo="123456"):
    t = datetime.now(timezone.utc)
    r = DB.pin_reset_codes.insert_one({"user_id": uid, "code_hash": reset_hash(codigo), "created_at": t + timedelta(seconds=1),
                                       "expires_at": t + timedelta(minutes=10), "used_at": None, "tentativas": 0})
    C["resets"].append(r.inserted_id)


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["s"] = criar_conta("senha", f"test_it153_senha_{SUF}@exemplo.com")
    E["c"] = criar_conta("carne")
    E["r"] = criar_conta("rh")
    E["o"] = criar_conta("outro")
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": C["docs"]}})
    DB.ppp_analyses.delete_many({"ppp_id": {"$in": C["ppp"]}})
    DB.cartas_entregas.delete_many({"entrega_id": {"$in": C["entregas"]}})
    DB.pin_reset_codes.delete_many({"_id": {"$in": C["resets"]}})
    for uid in C["users"]:
        DB.pin_reset_codes.delete_many({"user_id": uid})
        DB.cartas_entregas.delete_many({"user_id": uid})
        for c in ("simulacoes", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- Senha esquecida (mesmo código do PIN)
def test_pedir_codigo_ok_mesma_resposta():
    r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": E["s"]["cpf"], "email": f"test_it153_senha_{SUF}@exemplo.com"}, timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}, r.text
    assert DB.pin_reset_codes.count_documents({"user_id": E["s"]["uid"]}) == 1
    r2 = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": cpf_valido(), "email": "x@exemplo.com"}, timeout=30)
    assert r2.status_code == 200 and r2.json() == {"ok": True}


def test_senha_fraca_422():
    plantar_codigo(E["s"]["uid"])
    for s in ("abcdefgh", "12345678"):
        r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "123456", "senha": s}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "senha_fraca", r.text
    r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "123456", "senha": "ab1"}, timeout=30)
    assert r.status_code == 422


def test_codigo_errado_400_e_conta_tentativa():
    r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "000000", "senha": "NovaSenha1"}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido", r.text
    rec = DB.pin_reset_codes.find_one({"_id": C["resets"][-1]})
    assert rec["tentativas"] == 1 and rec["used_at"] is None


def test_codigo_certo_troca_senha_e_entra():
    r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "123456", "senha": "NovaSenha1"}, timeout=30)
    assert r.status_code == 200 and r.json()["ok"] is True, r.text
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": E["s"]["cpf"], "senha": "NovaSenha1"}, timeout=30)
    assert r.status_code == 200 and r.json()["user"]["user_id"] == E["s"]["uid"] and r.json()["session_token"], r.text
    # código já usado não serve de novo (nem para o PIN)
    r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "123456", "senha": "OutraSenha2"}, timeout=30)
    assert r.status_code == 400


def test_cinco_erros_invalidam_codigo():
    plantar_codigo(E["s"]["uid"], "654321")
    for _ in range(5):
        r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "111111", "senha": "OutraSenha2"}, timeout=30)
        assert r.status_code == 400
    r = requests.post(f"{BASE}/auth/senha/redefinir/confirmar", json={"cpf": E["s"]["cpf"], "codigo": "654321", "senha": "OutraSenha2"}, timeout=30)
    assert r.status_code == 400, r.text
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": E["s"]["cpf"], "senha": "NovaSenha1"}, timeout=30)
    assert r.status_code == 200, r.text  # senha continua a anterior


# ---- Entrega da carta ao RH
def _pdf(linhas):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for l in linhas:
        c.drawString(40, y, l)
        y -= 16
    c.save()
    return buf.getvalue()


def test_entrega_sem_carta_409():
    E["ppp"] = f"ppp_test{uuid.uuid4().hex[:8]}"
    DB.ppp_analyses.insert_one({"ppp_id": E["ppp"], "analysis_id": E["ppp"], "user_id": E["r"]["uid"], "status": "liberado", "files": ["TEST.pdf"],
                                "conferencia": {"periodos": [], "gerais": [], "dados": {"empresa": "TEST EMPRESA"}}, "value": 300.0, "created_at": datetime.now(timezone.utc)})
    C["ppp"].append(E["ppp"])
    r = requests.post(f"{BASE}/ppp/carta-correcao/enviar", json={"ppp_id": E["ppp"], "email": f"test_rh_{SUF}@exemplo.com", "empresa": "TEST Empresa"}, headers=E["r"]["h"], timeout=30)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PP-07", r.text


def test_entrega_email_invalido_422():
    r = requests.post(f"{BASE}/ppp/carta-correcao/enviar", json={"ppp_id": E["ppp"], "email": "nao-e-email"}, headers=E["r"]["h"], timeout=30)
    assert r.status_code == 422


def test_entrega_envia_e_lista():
    from test_iter151_teto_carta_assinada import assinado_pyhanko
    signed = assinado_pyhanko(_pdf(["TEST Carta de pedido de correcao do PPP", "Prezados, solicito a correcao do PPP."]))
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("c.pdf", signed, "application/pdf")}, headers=E["r"]["h"], timeout=30)
    assert r.status_code == 200, r.text
    E["sha"] = hashlib.sha256(signed).hexdigest()
    r = requests.post(f"{BASE}/ppp/carta-correcao/enviar", json={"ppp_id": E["ppp"], "email": f"TEST_RH_{SUF}@exemplo.com", "empresa": "TEST Empresa RH"}, headers=E["r"]["h"], timeout=60)
    if r.status_code == 502:
        pytest.fail(f"PP-09 envio de e-mail falhou: {r.text}")
    assert r.status_code == 200 and r.json()["ok"] and r.json()["entrega_id"].startswith("ce_"), r.text
    E["eid"] = r.json()["entrega_id"]
    C["entregas"].append(E["eid"])
    d = DB.cartas_entregas.find_one({"entrega_id": E["eid"]})
    assert d["sha256"] == E["sha"] and d["para"] == f"test_rh_{SUF}@exemplo.com" and d["email_id"]
    r = requests.get(f"{BASE}/ppp/carta-correcao/entregas", params={"ppp_id": E["ppp"]}, headers=E["r"]["h"], timeout=30)
    assert r.status_code == 200 and len(r.json()) == 1 and r.json()[0]["aberta"] is False and r.json()[0]["entrega_id"] == E["eid"], r.text
    r = requests.get(f"{BASE}/ppp/carta-correcao/entregas", params={"ppp_id": E["ppp"]}, headers=E["o"]["h"], timeout=30)
    assert r.status_code == 200 and r.json() == []


def test_link_publico_k_errado_404_e_certo_pdf():
    if "eid" not in E:
        pytest.skip("envio falhou")
    r = requests.get(f"{BASE}/carta/{E['eid']}", params={"k": "0" * 32}, timeout=30)
    assert r.status_code == 404
    r = requests.get(f"{BASE}/carta/{E['eid']}", params={"k": entrega_k(E["eid"])}, timeout=30)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and hashlib.sha256(r.content).hexdigest() == E["sha"]
    r = requests.get(f"{BASE}/ppp/carta-correcao/entregas", params={"ppp_id": E["ppp"]}, headers=E["r"]["h"], timeout=30)
    assert r.json()[0]["aberta"] is True and r.json()[0]["aberta_em"], r.text


def test_comprovante_pdf():
    if "eid" not in E:
        pytest.skip("envio falhou")
    from pypdf import PdfReader
    r = requests.get(f"{BASE}/ppp/carta-correcao/comprovante/{E['eid']}", headers=E["r"]["h"], timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200]
    txt = " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages).replace("\n", " ")
    print(txt[:1500])
    for s in (f"test_rh_{SUF}@exemplo.com", E["eid"], "TEST Empresa RH"):
        assert s in txt, s
    assert E["sha"][:20] in txt.replace(" ", "")
    assert "Ainda não aberto" not in txt
    r = requests.get(f"{BASE}/ppp/carta-correcao/comprovante/{E['eid']}", headers=E["o"]["h"], timeout=30)
    assert r.status_code == 404


def test_limite_5_por_dia_429():
    if "eid" not in E:
        pytest.skip("envio falhou")
    for i in range(4):
        eid = f"ce_test{uuid.uuid4().hex[:10]}"
        C["entregas"].append(eid)
        DB.cartas_entregas.insert_one({"entrega_id": eid, "user_id": E["r"]["uid"], "ppp_id": E["ppp"], "para": "x@exemplo.com", "empresa": "",
                                       "enviado_em": datetime.now(timezone.utc), "email_id": "TEST", "sha256": "x", "aberturas": []})
    r = requests.post(f"{BASE}/ppp/carta-correcao/enviar", json={"ppp_id": E["ppp"], "email": f"test_rh_{SUF}@exemplo.com"}, headers=E["r"]["h"], timeout=30)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "PP-08", r.text


# ---- Carnê: PDF escaneado de 3 páginas (uma guia por página)
def _png_guia(comp, pago):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 600), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    except OSError:
        f = ImageFont.load_default()
    for i, l in enumerate(["MINISTÉRIO DA PREVIDÊNCIA SOCIAL - INSS", "GUIA DA PREVIDÊNCIA SOCIAL - GPS", "1. NOME: MARIA TEST IT153",
                           "3. CÓDIGO DE PAGAMENTO: 1007", f"4. COMPETÊNCIA: {comp}", "5. IDENTIFICADOR (NIT): 123.45678.90-1",
                           "6. VALOR DO INSS: R$ 264,00", "11. TOTAL: R$ 264,00", f"AUTENTICAÇÃO BANCÁRIA: PAGO EM {pago} BANCO DO BRASIL"]):
        d.text((30, 30 + i * 55), l, fill="black", font=f)
    return img


def _upload(h, nome, data, mime, kind):
    r = requests.post(f"{BASE}/upload", files={"file": (nome, data, mime)}, data={"kind": kind}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    C["docs"].append(r.json()["doc_id"])
    return r.json()


def test_carne_pdf_escaneado_3_paginas():
    c = E["c"]
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": c["uid"], "slug": "simulacao-beneficio", "nome": "TEST simulacao", "centavos": 100,
                                   "forma": "PIX", "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    C["pedidos"].append(pid)
    rem = [f"{m:02d}/2019   2.500,00" for m in range(1, 13)]
    cnis = _pdf(["CADASTRO NACIONAL DE INFORMAÇÕES SOCIAIS - CNIS", "Extrato Previdenciário", "Nome: MARIA TEST IT153   Nascimento: 10/05/1970   Sexo: Feminino",
                 "Seq 1  Empregador: ACME COMERCIO LTDA  CNPJ 12.345.678/0001-90", "Data Início: 01/01/2019   Data Fim: 31/12/2019   Última Remuneração: 12/2019",
                 "Remunerações (competência  salário de contribuição):"] + rem + ["Não há outros vínculos ou contribuições registrados neste extrato."])
    _upload(c["h"], "cnis.pdf", cnis, "application/pdf", "cnis")
    pags = [_png_guia("04/2022", "15/05/2022"), _png_guia("05/2022", "15/06/2022"), _png_guia("06/2022", "15/07/2022")]
    b = io.BytesIO()
    pags[0].save(b, "PDF", save_all=True, append_images=pags[1:])
    from pypdf import PdfReader
    assert len(PdfReader(io.BytesIO(b.getvalue())).pages) == 3
    assert not "".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b.getvalue())).pages).strip()  # sem texto (escaneado)
    _upload(c["h"], "carne.pdf", b.getvalue(), "application/pdf", "guia_inss")
    t0 = time.time()
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=c["h"], timeout=280)
    print("leitura em", round(time.time() - t0, 1), "s")
    assert r.status_code == 200, r.text
    g = r.json()["guias"]
    print("guias:", g)
    assert g["lidas"] == 3, g
    assert g["fora_do_cnis"] == ["04/2022", "05/2022", "06/2022"], g
    vg = [v for v in r.json()["vinculos"] if v.get("fonte") == "guia"]
    assert len(vg) == 1 and vg[0]["inicio"] == "2022-04-01" and vg[0]["fim"] == "2022-06-30", vg
