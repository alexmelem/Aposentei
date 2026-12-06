"""Iter152: login CPF + senha (entrar, bloqueio próprio, criar/trocar senha) e guias GPS fora do CNIS na simulação.
Usa só contas TEST criadas aqui (apagadas por id) e pedidos plantados (nunca cobra no Asaas). Arquivos temporários em /tmp. Rode com -n 0."""
import io
import os
import random
import time
import uuid
from datetime import datetime
from pathlib import Path

import sys
sys.path.insert(0, "/app/backend/tests"); sys.path.insert(0, "/app/backend")
import conftest  # noqa
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path("/app/frontend") / ".env")
load_dotenv(Path("/app/backend/.env"))
BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
CRIADOS = {"users": [], "pedidos": [], "docs": []}
EST = {}
TESTE_CPF = "998.569.829-01"


def cpf_valido():
    while True:
        d = [random.randint(0, 9) for _ in range(9)]
        for n in (9, 10):
            d.append(sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10)
        s = "".join(map(str, d))
        if s != s[0] * 11 and not DB.users.find_one({"cpf": s}):
            return s


def criar_conta(nome):
    cpf = cpf_valido()
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it152l_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It152 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CRIADOS["users"].append(j["user"]["user_id"])
    DB.users.update_one({"user_id": j["user"]["user_id"]}, {"$set": {"cpf": cpf}, "$unset": {"password_hash": ""}})
    return {"uid": j["user"]["user_id"], "cpf": cpf, "h": {"Authorization": f"Bearer {j['session_token']}"}}


@pytest.fixture(scope="module", autouse=True)
def setup():
    EST["a"] = criar_conta("senha")
    EST["b"] = criar_conta("guias")
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": CRIADOS["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": CRIADOS["docs"]}})
    for uid in CRIADOS["users"]:
        for c in ("simulacoes", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- login por senha
def test_teste_entra_com_cpf_e_senha():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": TESTE_CPF, "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["session_token"] and j["user"]["email"] == "teste@inssfacil.com"
    assert "password_hash" not in j["user"] and "pin_hash" not in j["user"]
    me = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {j['session_token']}"}, timeout=30)
    assert me.status_code == 200 and me.json()["email"] == "teste@inssfacil.com"


def test_resposta_401_igual_inexistente_sem_senha_errada():
    rs = [requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": c, "senha": s}, timeout=30)
          for c, s in ((cpf_valido(), "qualquer123"), (EST["a"]["cpf"], "qualquer123"), (TESTE_CPF, "errada999"))]
    assert [r.status_code for r in rs] == [401, 401, 401], [r.text for r in rs]
    assert len({r.text for r in rs}) == 1, [r.text for r in rs]
    # a falha de teste@ foi a 1a da janela: zera para não deixar resíduo
    DB.users.update_one({"email": "teste@inssfacil.com"}, {"$set": {"senha_falhas": 0, "senha_janela": None}})


def test_get_put_senha_criar_trocar_validar():
    h = EST["a"]["h"]
    assert requests.get(f"{BASE}/auth/senha", headers=h, timeout=30).json() == {"tem_senha": False}
    assert requests.put(f"{BASE}/auth/senha", json={"senha": "abcdefgh"}, headers=h, timeout=30).status_code == 422  # sem número
    assert requests.put(f"{BASE}/auth/senha", json={"senha": "12345678"}, headers=h, timeout=30).status_code == 422  # sem letra
    assert requests.put(f"{BASE}/auth/senha", json={"senha": "abc123"}, headers=h, timeout=30).status_code == 422  # < 8
    r = requests.put(f"{BASE}/auth/senha", json={"senha": "Primeira1"}, headers=h, timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}, r.text
    assert requests.get(f"{BASE}/auth/senha", headers=h, timeout=30).json() == {"tem_senha": True}
    assert requests.put(f"{BASE}/auth/senha", json={"senha": "Segunda22"}, headers=h, timeout=30).status_code == 403  # sem 'atual'
    assert requests.put(f"{BASE}/auth/senha", json={"senha": "Segunda22", "atual": "errada"}, headers=h, timeout=30).status_code == 403
    r = requests.put(f"{BASE}/auth/senha", json={"senha": "Segunda22", "atual": "Primeira1"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    assert requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": EST["a"]["cpf"], "senha": "Primeira1"}, timeout=30).status_code == 401
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": EST["a"]["cpf"], "senha": "Segunda22"}, timeout=30)
    assert r.status_code == 200 and r.json()["user"]["user_id"] == EST["a"]["uid"]


def test_cpf_formatado_e_cru_entram():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text


def test_cinco_erros_bloqueiam_so_a_senha():
    a = EST["a"]
    DB.users.update_one({"user_id": a["uid"]}, {"$set": {"senha_falhas": 0, "senha_janela": None, "senha_bloqueio": None}})
    for _ in range(5):
        assert requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": a["cpf"], "senha": "Errada000"}, timeout=30).status_code == 401
    u = DB.users.find_one({"user_id": a["uid"]})
    assert u.get("senha_bloqueio"), "5 erros não gravaram senha_bloqueio"
    assert not u.get("pin_bloqueio")
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": a["cpf"], "senha": "Segunda22"}, timeout=30)
    assert r.status_code == 401, "senha certa entrou com bloqueio ativo"
    r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": a["cpf"], "pin": "4821"}, timeout=30)
    assert r.status_code == 200, f"PIN deveria continuar entrando: {r.text}"
    # trocar a senha (estando logado) libera o bloqueio
    r = requests.put(f"{BASE}/auth/senha", json={"senha": "Terceira33", "atual": "Segunda22"}, headers=a["h"], timeout=30)
    assert r.status_code == 200
    assert requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": a["cpf"], "senha": "Terceira33"}, timeout=30).status_code == 200


# ---- guias GPS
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


def _png_guia():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 600), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    except OSError:
        f = ImageFont.load_default()
    for i, l in enumerate(["MINISTÉRIO DA PREVIDÊNCIA SOCIAL - INSS", "GUIA DA PREVIDÊNCIA SOCIAL - GPS", "1. NOME: MARIA TEST IT152",
                           "3. CÓDIGO DE PAGAMENTO: 1007", "4. COMPETÊNCIA: 03/2021", "5. IDENTIFICADOR (NIT): 123.45678.90-1",
                           "6. VALOR DO INSS: R$ 264,00", "11. TOTAL: R$ 264,00", "AUTENTICAÇÃO BANCÁRIA: PAGO EM 15/04/2021 BANCO DO BRASIL"]):
        d.text((30, 30 + i * 55), l, fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def _upload(h, nome, data, mime, kind):
    r = requests.post(f"{BASE}/upload", files={"file": (nome, data, mime)}, data={"kind": kind}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])
    return r.json()


def test_guias_fora_do_cnis_viram_periodo():
    b = EST["b"]
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": b["uid"], "slug": "simulacao-beneficio", "nome": "TEST simulacao", "centavos": 100,
                                   "forma": "PIX", "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    CRIADOS["pedidos"].append(pid)
    rem = [f"{m:02d}/2019   2.500,00" for m in range(1, 13)]
    cnis = _pdf(["CADASTRO NACIONAL DE INFORMAÇÕES SOCIAIS - CNIS", "Extrato Previdenciário", "Nome: MARIA TEST IT152   Nascimento: 10/05/1970   Sexo: Feminino",
                 "Seq 1  Empregador: ACME COMERCIO LTDA  CNPJ 12.345.678/0001-90", "Data Início: 01/01/2019   Data Fim: 31/12/2019   Última Remuneração: 12/2019",
                 "Remunerações (competência  salário de contribuição):"] + rem + ["Não há outros vínculos ou contribuições registrados neste extrato."])
    _upload(b["h"], "cnis.pdf", cnis, "application/pdf", "cnis")
    gps_pdf = _pdf(["GUIA DA PREVIDÊNCIA SOCIAL - GPS (comprovantes de pagamento)", "Contribuinte: MARIA TEST IT152   NIT 123.45678.90-1",
                    "Guia 1 - Código de pagamento: 1007  Competência: 01/2021  Valor do INSS: R$ 264,00  Pago em 15/02/2021  Autenticação bancária: 8A7B6C",
                    "Guia 2 - Código de pagamento: 1007  Competência: 02/2021  Valor do INSS: R$ 264,00  Pago em 15/03/2021  Autenticação bancária: 9D8E7F",
                    "Guia 3 - Código de pagamento: 1007  Competência: 06/2019  Valor do INSS: R$ 264,00  Pago em 15/07/2019  Autenticação bancária: 1A2B3C"])
    _upload(b["h"], "guias.pdf", gps_pdf, "application/pdf", "guia_inss")
    _upload(b["h"], "guia_foto.png", _png_guia(), "image/png", "guia_inss")
    t0 = time.time()
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=b["h"], timeout=240)
    print("leitura em", round(time.time() - t0, 1), "s")
    assert r.status_code == 200, r.text
    j = r.json()
    EST["leitura"] = j
    print("guias:", j.get("guias"), "vinculos:", j.get("vinculos"), "tempo:", j.get("tempo", {}).get("cnis"))
    g = j["guias"]
    assert g["lidas"] >= 4, g
    assert g["fora_do_cnis"] == ["01/2021", "02/2021", "03/2021"], g
    assert g["ja_no_cnis"] == 1, g
    vg = [v for v in j["vinculos"] if v.get("fonte") == "guia"]
    assert len(vg) == 1 and vg[0]["inicio"] == "2021-01-01" and vg[0]["fim"] == "2021-03-31", vg
    div = [d for d in j["divergencias"] if d["tipo"] == "guia_ausente_cnis"]
    assert len(div) == 1 and div[0]["competencias"] == ["01/2021", "02/2021", "03/2021"]
    rems = {x["competencia"]: x["valor"] for x in j["remuneracoes"]}
    assert rems.get("01/2021") == 1320.0, rems  # 264 / 20%
    tc = j["tempo"]["cnis"]["tc"]
    print("tc:", tc)
    assert tc["anos"] * 12 + tc["meses"] >= 15 if isinstance(tc, dict) else True


def test_requerimento_traz_competencias_por_guia():
    if "leitura" not in EST:
        pytest.skip("leitura falhou")
    r = requests.get(f"{BASE}/simulacao/consumidor/requerimento", headers=EST["b"]["h"], timeout=60)
    assert r.status_code == 200, r.text
    from pypdf import PdfReader
    txt = " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages).replace("\n", " ") if r.content[:4] == b"%PDF" else r.text
    print(txt[:1200])
    assert "01/2021, 02/2021, 03/2021" in txt, txt[:1500]
    assert "guias de pagamento (GPS)" in txt
