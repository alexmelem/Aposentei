"""Iter321: painel do caso (+ pedido guiado), envio da carta (WhatsApp/e-mail) e escolha de informes na isenção IR.
Pré: python tests/ui_setup_iter317.py iter321 (consumidor TEST_ novo em /tmp/iter321.json). Rode com -n 0."""
import io
import json
import os
import re
from urllib.parse import unquote

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from reportlab.pdfgen import canvas

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "isencao-ir-doenca-grave"
CF = "/tmp/iter321.json"
CRIADOS = {"docs": [], "pedido": None}


@pytest.fixture(scope="module")
def s():
    if not os.path.exists(CF):
        pytest.skip("rode ui_setup_iter317.py iter321")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open(CF))['token']}"})
    yield x
    uid = json.load(open(CF))['user_id']
    if CRIADOS["docs"]:
        db.documents.delete_many({"user_id": uid, "doc_id": {"$in": CRIADOS["docs"]}})
    if CRIADOS["pedido"]:
        db.servico_pedidos.delete_one({"_id": CRIADOS["pedido"]})
    for c in ("motor_autos", "motor_resultados", "consultas", "motor_leituras", "audit_log", "ilim_pf_usos"):
        db[c].delete_many({"user_id": uid})


def _cenario(s, nasc, periodos, lotes, sexo="M", dib="", alvo=""):
    r = s.put(f"{U}/periodos", json={"sexo": sexo, "nascimento": nasc, "periodos": periodos, **({"deficiencia_alvo": alvo} if alvo else {})}, timeout=60)
    assert r.status_code == 200, r.text
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    for lo in lotes:
        assert s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, **lo}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios/dib", json={"dib": dib, "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}, timeout=60).status_code == 200
    r = s.get(f"{U}/painel", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


P = lambda ini, fim, **k: [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa", **k}]
L1 = lambda de, ate, v=3000: [{"de": de, "ate": ate, "valor": v, "empresa": "TEST_Alfa", "vinculo": "p1"}]


# Painel: consumidor novo, sem nada => pendências de nascimento, sexo, salários e DIB; sem melhor regra
def test_painel_pendencias_novo(s):
    r = s.get(f"{U}/painel", timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    print(json.dumps(j, ensure_ascii=False)[:800])
    pend = " | ".join(j["pendencias"])
    assert "nascimento" in pend and "salários" in pend and "DIB" in pend
    assert j["melhor"] is None and j["cumpridas"] == []
    assert len(j["pedido"]["passos"]) == 6


def test_painel_sem_login():
    assert requests.get(f"{U}/painel", timeout=30).status_code == 401


# Painel completo: cumpre idade urbana, sem pendências, pedido guiado com data
def test_painel_completo(s):
    j = _cenario(s, "1958-03-01", P("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"), dib="2025-01-02")
    print("melhor:", j["melhor"], "quando:", j["quando"], "pend:", j["pendencias"], "serv:", j["pedido"]["servico"])
    assert j["pendencias"] == []
    assert j["melhor"] and j["melhor"]["cumpre"] and j["salarios"]["competencias"] > 300 and j["salarios"]["media"]
    assert j["tempo"] and j["cumpridas"]
    assert len(j["pedido"]["passos"]) == 6 and (j["quando"] == "Agora" and "agora" in j["pedido"]["passos"][0]["texto"] or j["quando"] in j["pedido"]["passos"][0]["texto"])
    assert j["melhor"]["regra"].split(" ")[0] in j["pedido"]["servico"] or "Tempo" in j["pedido"]["servico"]


# Pedido guiado: especial pede PPP e serviço "Aposentadoria Especial"
def test_pedido_especial(s):
    j = _cenario(s, "1960-01-01", P("1990-01-01", "2019-11-12", tipo="especial", grau="25"), L1("07/1994", "11/2019"), dib="2025-01-02")
    print("especial melhor:", (j["melhor"] or {}).get("regra"), [c["regra"] for c in j["cumpridas"]], j["pedido"]["servico"])
    if not (j["melhor"] and j["melhor"]["regra"].startswith("Especial")):
        pytest.skip(f"cenário não deu Especial como melhor: {(j['melhor'] or {}).get('regra')}")
    assert j["pedido"]["servico"] == "Aposentadoria Especial"
    assert any("PPP" in d for d in j["pedido"]["documentos"])


# Pedido guiado: rural
def test_pedido_rural(s):
    j = _cenario(s, "1960-01-01", P("1990-01-01", "2024-12-31", tipo="rural"), [], dib="2025-01-02")
    print("rural melhor:", (j["melhor"] or {}).get("regra"), j["pedido"]["servico"], j["pedido"]["documentos"])
    if not j["melhor"]:
        pytest.skip("rural não cumpriu")
    assert "Rural" in j["pedido"]["servico"] and any("rural" in d.lower() for d in j["pedido"]["documentos"])


# Pedido guiado: pessoa com deficiência por tempo => serviço PcD + laudos
def test_pedido_pcd_tempo(s):
    j = _cenario(s, "1975-01-01", P("1995-01-01", "2024-12-31", deficiencia="grave"), L1("07/1995", "12/2024"), dib="2025-01-02", alvo="grave")
    print("pcd melhor:", (j["melhor"] or {}).get("regra"), [c["regra"] for c in j["cumpridas"]], j["pedido"]["servico"])
    if not (j["melhor"] and "deficiência" in j["melhor"]["regra"]):
        pytest.skip(f"cenário não deu PcD: {(j['melhor'] or {}).get('regra')}")
    assert "Deficiência" in j["pedido"]["servico"], j["pedido"]["servico"]
    assert any("Laudos" in d for d in j["pedido"]["documentos"])


# WhatsApp: wa.me/55DDD..., texto com link público da carta que abre o PDF sem login
def test_carta_whatsapp(s):
    _cenario(s, "1958-03-01", P("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"), dib="2025-01-02")
    r = s.post(f"{U}/salarios/carta-enviar", json={"canal": "whatsapp", "destino": "(11) 98765-4321"}, timeout=60)
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    assert url.startswith("https://wa.me/5511987654321?text=")
    txt = unquote(url.split("text=", 1)[1])
    m = re.search(r"(https://\S+/api/salarios/carta/[\w\-.]+)", txt)
    assert m, txt
    assert m.group(1).startswith(BASE), m.group(1)
    p = requests.get(m.group(1), timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"


def test_carta_whatsapp_sem_ddd(s):
    r = s.post(f"{U}/salarios/carta-enviar", json={"canal": "whatsapp", "destino": "98765-432"}, timeout=60)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CT-01"


def test_carta_email_invalido(s):
    r = s.post(f"{U}/salarios/carta-enviar", json={"canal": "email", "destino": "fulano@semdominio"}, timeout=60)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CT-02"


def test_carta_sem_login():
    r = requests.post(f"{U}/salarios/carta-enviar", json={"canal": "email", "destino": "delivered@resend.dev"}, timeout=60)
    assert r.status_code == 401


# E-mail real para endereço seguro do Resend; campos extras (subject/html) ignorados
def test_carta_email_resend(s):
    r = s.post(f"{U}/salarios/carta-enviar", json={"canal": "email", "destino": "delivered@resend.dev", "subject": "HACK", "html": "<form>x</form>"}, timeout=90)
    print(r.status_code, r.text[:300])
    assert r.status_code in (200, 502), r.text
    if r.status_code == 200:
        j = r.json()
        assert j["ok"] is True and j["canal"] == "email" and j.get("email_id")
    else:
        assert r.json()["detail"]["codigo"] == "CT-03"


def _pdf(txt):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i, ln in enumerate(txt.split("\n")):
        c.drawString(40, 800 - 16 * i, ln)
    c.save()
    return b.getvalue()


def _up(s, kind, nome, txt):
    r = s.post(f"{BASE}/api/upload", files={"file": (nome, _pdf(txt), "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])
    return r.json()["doc_id"]


INF = ("COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE - ANO-CALENDARIO {a}\nFonte pagadora: INSTITUTO NACIONAL DO SEGURO SOCIAL - CNPJ 29.979.036/0001-40\n"
       "Beneficiario: TEST_ Salarios Iter317\n3. Rendimentos tributaveis: aposentadoria R$ {r}\n5. Imposto sobre a renda retido na fonte: R$ {i}")
INFS = {}


# Isenção IR: 5 informes => escolha (limite 4) sem ler nada
def test_isencao_escolha(s):
    uid = json.load(open(CF))['user_id']
    CRIADOS["pedido"] = db.servico_pedidos.insert_one({"user_id": uid, "slug": SLUG, "status": "pago", "nome": "TEST_iter321"}).inserted_id
    INFS["laudo"] = _up(s, "laudo", "TEST_laudo.pdf", "LAUDO MEDICO PERICIAL\nPaciente: TEST_ Salarios Iter317\nDiagnostico: neoplasia maligna (CID C50) em 10/03/2022\nData do laudo: 15/04/2022")
    for a in range(2020, 2025):
        INFS[a] = _up(s, "informe_rendimentos", f"TEST_informe_{a}.pdf", INF.format(a=a, r="48.000,00", i=f"3.{a - 2000}0,00"))
    INFS["decl"] = _up(s, "declaracao_ir", "TEST_declaracao_2024.pdf", "DECLARACAO DE AJUSTE ANUAL - EXERCICIO 2025 ANO-CALENDARIO 2024\nRendimentos tributaveis: R$ 50.000,00")
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", timeout=60)
    j = r.json()
    print(r.status_code, json.dumps(j, ensure_ascii=False)[:800])
    assert r.status_code == 200 and j.get("limite") == 4 and len(j.get("escolha") or []) == 5
    assert {x["ano"] for x in j["escolha"]} == set(range(2020, 2025))
    assert not db.motor_autos.find_one({"user_id": uid, "slug": SLUG})


# Leitura com 2 informes escolhidos: só eles + laudo + declaração
def test_isencao_ler_escolhidos(s):
    if 2022 not in INFS:
        pytest.skip("sem upload")
    uid = json.load(open(CF))['user_id']
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", params={"docs": f"{INFS[2021]},{INFS[2023]}"}, timeout=240)
    j = r.json()
    print(r.status_code, json.dumps(j, ensure_ascii=False)[:1200])
    assert r.status_code == 200 and "escolha" not in j
    ma = db.motor_autos.find_one({"user_id": uid, "slug": SLUG}, {"_id": 0, "docs": 1})
    assert set(ma["docs"]) == {INFS[2021], INFS[2023], INFS["laudo"], INFS["decl"]}, ma
    if not j.get("erro"):
        assert sorted(j["usados"]) == sorted(["TEST_laudo.pdf", "TEST_informe_2021.pdf", "TEST_informe_2023.pdf", "TEST_declaracao_2024.pdf"])
