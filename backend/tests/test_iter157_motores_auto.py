"""Iter157: autopreenchimento dos motores (/motores/{slug}/auto com Meus documentos; /ler e /office/.../ler com vários arquivos file0..file5,
413 MO-04, 422 MO-07) e correções (guia: juros 0 no mês do vencimento, pagamento no passado vira hoje; isenção ignora ano futuro; MO-01 com rótulo).
Cria só dados TEST_ e apaga por id. Rode com -n 0."""
import io
import os
import sys
import uuid
from datetime import date, datetime

import pytest
import requests
from PIL import Image, ImageDraw

sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
SLUG = "isencao-ir-doenca-grave"
C = {"users": [], "offices": [], "pedidos": [], "docs": []}
E = {}


def png(txt):
    im = Image.new("RGB", (700, 220), "white")
    ImageDraw.Draw(im).text((10, 90), txt, fill="black")
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it157_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It157 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["uid"], E["h"] = conta("pago")
    E["uid2"], E["h2"] = conta("naopago")
    pid = f"ped_test_{SUF}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid"], "slug": SLUG, "status": "pago", "origem": "TEST_it157", "created_at": datetime.utcnow()})
    C["pedidos"].append(pid)
    _, h = conta("dono_contabil")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It157 contabil {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    if r.status_code == 200:
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E["off"] = (h, oid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                     "valor_pago": 0.0, "origem": "TEST_it157", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    else:
        print("OFFICE FAIL", r.status_code, r.text)
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": C["docs"]}})
    for oid in C["offices"]:
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "motor_leituras", "motor_resultados"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "motor_leituras", "documents"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- /auto
def test_auto_nao_pago_402():
    r = requests.post(f"{BASE}/motores/{SLUG}/auto", headers=E["h2"], timeout=30)
    assert r.status_code == 402, r.text


def test_auto_sem_documentos():
    r = requests.post(f"{BASE}/motores/{SLUG}/auto", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    print("AUTO VAZIO", j)
    assert j["usados"] == [] and "laudo" in j["faltam"] and "informe_rendimentos" in j["faltam"], j


def test_auto_com_laudo_enviado():
    r = requests.post(f"{BASE}/upload", files={"file": ("TEST_laudo.png", png("LAUDO MEDICO - Paciente TEST - Neoplasia maligna CID C50 - inicio da doenca 10/03/2022 - Dr X CRM 1234 - SUS"), "image/png")},
                      data={"kind": "laudo"}, headers=E["h"], timeout=60)
    assert r.status_code == 200, r.text
    C["docs"].append(r.json().get("doc_id"))
    r = requests.post(f"{BASE}/motores/{SLUG}/auto", headers=E["h"], timeout=150)
    print("AUTO LAUDO", r.status_code, r.text[:600])
    if r.status_code == 502:
        assert r.json()["detail"]["codigo"] == "MO-05"
        pytest.skip("IA indisponível (MO-05)")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["usados"] == ["TEST_laudo.png"], j
    assert "laudo" not in j["faltam"] and "informe_rendimentos" in j["faltam"], j
    assert isinstance(j["dados"], dict) and isinstance(j["conferencia"], list), j


# ---- /ler com vários arquivos
def test_ler_dois_arquivos_file0_file1():
    files = {"file0": ("a.png", png("LAUDO - Neoplasia maligna - inicio 10/03/2022"), "image/png"),
             "file1": ("b.png", png("Informe de rendimentos 2023 - rendimento 60.000,00 - IR retido 6.000,00"), "image/png")}
    r = requests.post(f"{BASE}/motores/{SLUG}/ler", files=files, headers=E["h"], timeout=150)
    print("LER2", r.status_code, r.text[:600])
    assert r.status_code == 200 or (r.status_code == 502 and r.json()["detail"]["codigo"] == "MO-05"), r.text
    if r.status_code == 200:
        assert isinstance(r.json()["dados"], dict) and "conferencia" in r.json()


def test_ler_sem_arquivo_422_mo07():
    r = requests.post(f"{BASE}/motores/{SLUG}/ler", data={"x": "1"}, headers=E["h"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MO-07", r.text


def test_ler_sete_arquivos_413_mo04():
    files = {f"file{i}": (f"{i}.png", b"\x89PNGxx", "image/png") for i in range(7)}
    r = requests.post(f"{BASE}/motores/{SLUG}/ler", files=files, headers=E["h"], timeout=60)
    assert r.status_code == 413 and r.json()["detail"]["codigo"] == "MO-04", r.text


def test_ler_arquivo_grande_413_mo04():
    r = requests.post(f"{BASE}/motores/{SLUG}/ler", files={"file0": ("g.pdf", b"%PDF" + b"0" * (15 * 1024 * 1024 + 10), "application/pdf")}, headers=E["h"], timeout=120)
    print("GRANDE", r.status_code, r.text[:200])
    assert r.status_code == 413, r.text
    if r.headers.get("content-type", "").startswith("application/json"):
        assert r.json()["detail"]["codigo"] == "MO-04"


def test_ler_nao_pago_402():
    r = requests.post(f"{BASE}/motores/{SLUG}/ler", files={"file0": ("a.png", png("x"), "image/png")}, headers=E["h2"], timeout=30)
    assert r.status_code == 402, r.text


def test_office_ler_multi_e_validacoes():
    if "off" not in E:
        pytest.fail("office contabil não criado")
    h, _ = E["off"]
    r = requests.post(f"{BASE}/office/motores/{SLUG}/ler", data={"x": "1"}, headers=h, timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "MO-07", r.text
    r = requests.post(f"{BASE}/office/motores/{SLUG}/ler", files={f"file{i}": (f"{i}.png", b"\x89PNGxx", "image/png") for i in range(7)}, headers=h, timeout=60)
    assert r.status_code == 413 and r.json()["detail"]["codigo"] == "MO-04", r.text
    files = {"file0": ("a.png", png("Informe de rendimentos 2024 - IR retido 3.000,00"), "image/png"), "file": ("b.png", png("Laudo - Cardiopatia grave - 01/02/2023"), "image/png")}
    r = requests.post(f"{BASE}/office/motores/{SLUG}/ler", files=files, headers=h, timeout=150)
    print("OFFICE LER", r.status_code, r.text[:500])
    assert r.status_code == 200 or (r.status_code == 502 and r.json()["detail"]["codigo"] == "MO-05"), r.text


# ---- correções dos cálculos
def test_guia_mesmo_mes_juros_zero():
    r = M.guia_atraso({"categoria": "ci_20", "data_pagamento": "26/11/2026", "linhas": [{"competencia": "10/2026", "salario": "1621"}]}, date(2026, 11, 26), None)
    ln = r["tabela"]["linhas"][0]
    print("MESMO MES", ln)
    assert ln[4] == M._brl(0), ln
    assert ln[3] != M._brl(0), ln


def test_guia_data_passado_vira_hoje():
    hoje = date(2026, 12, 10)
    r = M.guia_atraso({"categoria": "ci_20", "data_pagamento": "01/01/2020", "linhas": [{"competencia": "10/2026", "salario": "1621"}]}, hoje, {})
    ln = r["tabela"]["linhas"][0]
    print("PASSADO", ln)
    assert ln[-1] == f"{(hoje - M._vencimento((2026, 10))).days} dias de atraso", ln


def test_isencao_ignora_ano_futuro():
    r = M.isencao_ir({"doenca": "Neoplasia maligna (câncer)", "data_laudo": "10/03/2022",
                      "linhas": [{"ano": "2023", "ir_retido": "6000"}, {"ano": "2027", "ir_retido": "9000"}]}, date(2026, 12, 10))
    anos = [x[0] for x in r["tabela"]["linhas"]]
    assert anos == ["2023"], anos
    assert any("2027" in a["texto"] for a in r["achados"]), r["achados"]
    assert "6.000,00" in r["resumo"][2]["valor"], r["resumo"]


def test_mo01_usa_rotulo_da_tela():
    r = requests.post(f"{BASE}/motores/restituicao-teto", json={"dados": {"linhas": [{"competencia": "03/2025", "descontado": "650"}]}}, headers=E["h"], timeout=30)
    # consumidor sem pagamento deste slug -> 402; testa a mensagem direto no motor
    with pytest.raises(M.Entrada) as ex:
        M.restituicao_teto({"linhas": [{"competencia": "03/2025", "descontado": "650"}]}, date(2026, 12, 10))
    print("MO01", ex.value, r.status_code)
    assert str(ex.value) == 'Linha 1: preencha "Remuneração".', str(ex.value)
