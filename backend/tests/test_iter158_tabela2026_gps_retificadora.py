"""Iter158: tabela 2026 (Portaria MPS/MF 13/2026), GPS em formato oficial (consumidor e escritório) e blocos da retificadora
da isenção de IR por doença grave (API + PDF). Cria só dados TEST_ e apaga por id. Rode com -n 0."""
import io
import os
import sys
import uuid
from datetime import date, datetime

import pytest
import requests

sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": [], "confs": []}
E = {}

GUIA = {"categoria": "ci_20", "nome": "TEST_Maria da Silva", "contato": "(11) 99999-0000 Rua A, 10", "nit": "123.45678.90-1",
        "linhas": [{"competencia": "01/2026", "salario": "3000"}, {"competencia": "11/2026", "salario": "10000"}]}
ISEN = {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "10/03/2023", "tem_65": "sim",
        "linhas": [{"ano": "2023", "rendimento": "60000", "ir_retido": "6000", "decimo_terceiro": "5000", "ir_13": "500"},
                   {"ano": "2024", "rendimento": "60000", "ir_retido": "6000"}]}


def _pdf_text(b: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it158_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It158 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["tok"] = r.json()["session_token"]
    E["uid"], E["h"] = conta("cons")
    _, h = conta("dono_contabil")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It158 contabil {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    if r.status_code == 200:
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E["contabil"] = (h, oid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                     "valor_pago": 0.0, "origem": "TEST_it158", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    for slug in ("guia-contribuicao-atraso", "isencao-ir-doenca-grave"):
        p = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=E["adm"], timeout=30)
        assert p.status_code == 200, p.text
        if p.json().get("pedido_id"):
            C["pedidos"].append(p.json()["pedido_id"])
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.conferencias_motor.delete_many({"motor_id": {"$in": C["confs"]}})
    for oid in C["offices"]:
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- tabela 2026 (unidade)
def test_contrib_2026_teto():
    assert M.contrib_empregado(10000, (2026, 1)) == 988.09
    assert M.teto((2026, 1)) == 8475.55 and M.sm((2026, 6)) == 1621.00
    assert M.contrib_empregado(1621, (2026, 1)) == round(1621 * .075, 2)
    assert "Portaria Interministerial MPS/MF nº 13" in M.AVISO_TAB and "8.475,55" in M.AVISO_TAB


# ---- GPS consumidor
def test_guia_consumidor_guias_e_gps():
    r = requests.post(f"{BASE}/motores/guia-contribuicao-atraso", json={"dados": GUIA}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    E["guia"] = j
    print("GUIAS", j["guias"], "GPS", j["gps"])
    assert j["gps"] == {"nome": GUIA["nome"], "contato": GUIA["contato"]}
    assert len(j["guias"]) >= 1
    for g in j["guias"]:
        assert set(g) >= {"competencia", "codigo", "identificador", "valor_inss", "acrescimos", "total", "vencimento"}
        assert g["codigo"] == "1007" and g["identificador"] == "123.45678.90-1"
        assert abs(g["valor_inss"] + g["acrescimos"] - g["total"]) < 0.02
    g11 = next((g for g in j["guias"] if g["competencia"] == "11/2026"), None)
    assert g11 and g11["valor_inss"] == round(8475.55 * .20, 2)  # salário 10.000 limitado ao teto 2026


def test_gps_pdf_consumidor():
    rid = E["guia"]["rid"]
    p = requests.get(f"{BASE}/motores/resultado/{rid}/gps", params={"token": E["tok"]}, timeout=60)
    assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF", (p.status_code, p.text[:200])
    t = " ".join(_pdf_text(p.content).split())
    for s in ("GPS", "CÓDIGO DE PAGAMENTO", "1007", "123.45678.90-1", "TEST_Maria da Silva", "11. TOTAL"):
        assert s in t, (s, t[:500])


def test_gps_sem_guias_404_mo08():
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave", json={"dados": ISEN}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    E["isen"] = r.json()
    p = requests.get(f"{BASE}/motores/resultado/{r.json()['rid']}/gps", headers=E["adm"], timeout=30)
    assert p.status_code == 404 and p.json()["detail"]["codigo"] == "MO-08", p.text


def test_gps_de_outro_usuario_404():
    p = requests.get(f"{BASE}/motores/resultado/{E['guia']['rid']}/gps", headers=E["h"], timeout=30)
    assert p.status_code == 404, p.text


def test_nit_invalido_alerta():
    d = {**GUIA, "nit": "123"}
    r = requests.post(f"{BASE}/motores/guia-contribuicao-atraso", json={"dados": d}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    assert any("11 dígitos" in a["texto"] for a in r.json()["achados"]), r.json()["achados"]


# ---- GPS escritório (contábil)
def test_guia_escritorio_gps():
    if "contabil" not in E:
        pytest.fail("não criou escritório contábil")
    h, _ = E["contabil"]
    requests.post(f"{BASE}/espaco/servico/guia-contribuicao-atraso/usar", json={"key": f"test_{SUF}_g"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/office/motores/guia-contribuicao-atraso", json={"dados": GUIA}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["guias"] and j["gps"]["nome"] == GUIA["nome"]
    p = requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/gps", headers=h, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF", (p.status_code, p.text[:200])
    # o escritório não lê GPS de resultado de consumidor
    p2 = requests.get(f"{BASE}/office/motores/resultado/{E['guia']['rid']}/gps", headers=h, timeout=30)
    assert p2.status_code == 404


# ---- retificadora da isenção de IR
def test_isencao_blocos():
    j = E["isen"]
    b = j["blocos"]
    print("BLOCOS", b)
    assert [x["titulo"] for x in b] == ["Retificadora 2024 (ano-calendário 2023)", "Retificadora 2025 (ano-calendário 2024)"]
    r0 = {i["rotulo"]: i["valor"] for i in b[0]["itens"]}
    assert "Declaração" in r0 and "retificadora" in r0["Declaração"].lower()
    k11 = next(k for k in r0 if "código 11" in k)
    assert "29.979.036/0001-40" in r0[k11]
    # 2023 laudo em março: 10/12 isento → 50.000 + 13º inteiro (laudo até novembro, regra iter159) = 55.000
    assert "R$ 55.000,00" in r0[k11], r0[k11]
    kpj = next(k for k in r0 if "Tributáveis Recebidos de PJ" in k)
    assert "R$ 10.000,00" in r0[kpj] and "R$ 6.000,00" in r0[kpj]
    assert any("13º" in k for k in r0) and any("código 10" in k for k in r0)
    assert "Resultado esperado" in r0 and "R$ 5.000,00" in r0["Resultado esperado"]
    r1 = {i["rotulo"]: i["valor"] for i in b[1]["itens"]}
    assert not any("13º salário" in k for k in r1)  # sem 13º informado
    assert "R$ 6.000,00" in r1["Resultado esperado"]


def test_isencao_sem_65_sem_bloco_codigo10():
    d = {**ISEN, "tem_65": "nao", "cnpj_fonte": "11.222.333/0001-81", "nome_fonte": "TEST_Fundo"}
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave", json={"dados": d}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json()["rid"])
    itens = r.json()["blocos"][0]["itens"]
    assert not any("código 10" in i["rotulo"] for i in itens)
    assert any("11.222.333/0001-81" in i["valor"] and "TEST_Fundo" in i["valor"] for i in itens)


def test_isencao_pdf_inclui_blocos():
    p = requests.get(f"{BASE}/motores/resultado/{E['isen']['rid']}/pdf", params={"token": E["tok"]}, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    t = " ".join(_pdf_text(p.content).split())
    assert "Retificadora 2024" in t and "29.979.036/0001-40" in t, t[-1500:]


# ---- regressão: rota antiga /conferencia/motor/{id}/pdf (nome _motor_pdf redefinido no fim do server.py)
def test_conferencia_motor_pdf_antigo():
    r = requests.post(f"{BASE}/admin/motor/rodar/{E['uid']}", headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    mid = r.json().get("motor_id") or DB.conferencias_motor.find_one({"user_id": E["uid"]}, sort=[("created_at", -1)])["motor_id"]
    C["confs"].append(mid)
    p = requests.get(f"{BASE}/conferencia/motor/{mid}/pdf", headers=E["h"], timeout=30)
    print("CONF PDF", p.status_code, p.text[:200])
    assert p.status_code != 500, "GET /api/conferencia/motor/{id}/pdf → 500 (TypeError: _motor_pdf sombreado)"
