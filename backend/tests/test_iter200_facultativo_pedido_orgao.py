"""Iter200: planejamento (sócio que não trabalha na empresa -> quadro 'contribuir como facultativo') e
modelo de pedido ao órgão (POST /api/pedidos-orgao DTC/DTS e CTC; GET docx; isolamento por usuário).
Dados TEST criados (servico_pedidos, motor_resultados, pedidos_orgao) são apagados por id no final."""
import io
import os
import re
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
E = {"rids": [], "peds": [], "pos": []}
FAC = "Sócio que não trabalha na empresa: contribuir como facultativo"
PLAN = {"cliente": "TEST_ 200", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["adm_tok"] = r.json()["session_token"]
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    E["tok"] = r.json()["session_token"]
    E["cli"] = {"Authorization": f"Bearer {E['tok']}"}
    u = DB.users.find_one({"email": "teste@inssfacil.com"})
    E["uid"], E["name"], E["cpf"] = u["user_id"], u.get("name"), u.get("cpf")
    pid = f"sp_TEST200_{uuid.uuid4().hex[:6]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid"], "slug": "planejamento-empresario", "nome": "TEST_ planejamento", "centavos": 0,
                                   "forma": "PIX", "periodicidade": None, "status": "pago", "created_at": datetime.now(timezone.utc), "isento": True})
    E["peds"].append(pid)
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": E["peds"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": E["rids"]}})
    DB.lembretes_planejamento.delete_many({"rid": {"$in": E["rids"]}})
    DB.pedidos_orgao.delete_many({"pid": {"$in": E["pos"]}})


def rodar(dados, h=None):
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": dados}, headers=h or E["cli"], timeout=60)
    assert r.status_code == 200, r.text[:400]
    j = r.json()
    if j.get("rid"):
        E["rids"].append(j["rid"])
    return j


def bloco(r, t):
    return next((b for b in r.get("blocos") or [] if b["titulo"] == t), None)


def brl(s):
    m = re.search(r"R\$\s?([\d\.]+,\d{2})", s)
    return float(m.group(1).replace(".", "").replace(",", ".")) if m else None


# --- quadro de facultativo (consumidor)
def test_facultativo_bloco_socio_nao_remunerado():
    j = rodar({**PLAN, "socio_sem_inss": "sim", "socio_remunerado": "nao"})
    b = bloco(j, FAC)
    assert b, [x["titulo"] for x in j["blocos"]]
    rot = [i["rotulo"] for i in b["itens"]]
    print("FAC itens:", *[f"{i['rotulo']}: {i['valor']}" for i in b["itens"]], sep="\n  ")
    for k in ("Quem pode", "Plano simplificado (11% do mínimo)", "20% sobre o salário mínimo", "20% sobre o teto", "Sem contribuir", "Como pagar"):
        assert k in rot, (k, rot)
    # meta 4000 está entre mínimo e teto -> linha da meta
    assert "20% sobre a base da meta" in rot, rot
    it = {i["rotulo"]: i["valor"] for i in b["itens"]}
    v11, v20 = brl(it["Plano simplificado (11% do mínimo)"]), brl(it["20% sobre o salário mínimo"])
    assert v11 and v20 and abs(v11 / 0.11 - v20 / 0.20) < 0.2, (v11, v20)
    for k in ("20% sobre o salário mínimo", "20% sobre a base da meta", "20% sobre o teto"):
        assert "por mês" in it[k] and "até aposentar" in it[k] and "aposentadoria estimada" in it[k], it[k]
    assert "só à aposentadoria por idade" in it["Plano simplificado (11% do mínimo)"]
    assert "1406" in it["Como pagar"] and "1473" in it["Como pagar"]
    assert any(a["nivel"] == "ok" and a["texto"].startswith("Como facultativo") for a in j["achados"])
    # ordem crescente de custo
    vals = [brl(it[k]) for k in ("Plano simplificado (11% do mínimo)", "20% sobre o salário mínimo", "20% sobre a base da meta", "20% sobre o teto")]
    assert vals == sorted(vals), vals


def test_facultativo_sem_bloco_quando_remunerado():
    j = rodar({**PLAN, "socio_sem_inss": "sim", "socio_remunerado": "sim", "socio_anos": 3})
    assert not bloco(j, FAC)
    assert not any(a["texto"].startswith("Como facultativo") for a in j["achados"])


def test_facultativo_sem_bloco_sem_socio():
    j = rodar(PLAN)
    assert not bloco(j, FAC)


def test_facultativo_meta_acima_teto_sem_linha_meta():
    j = rodar({**PLAN, "valor_desejado": 20000, "socio_sem_inss": "sim", "socio_remunerado": "nao"})
    b = bloco(j, FAC)
    assert b
    assert "20% sobre a base da meta" not in [i["rotulo"] for i in b["itens"]]


# --- pedidos ao órgão
def test_pedido_dtc():
    r = requests.post(f"{BASE}/pedidos-orgao", headers=E["cli"], json={"tipo": "dtc", "orgao": "TEST_ Prefeitura de Curitiba", "cargo": "Auxiliar",
                                                                        "inicio": "01/02/2001", "fim": "30/06/2008", "cidade": "Curitiba"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    E["pos"].append(j["pid"])
    E["dtc"] = j["pid"]
    t = j["texto"]
    print(t)
    assert j["pid"].startswith("po_") and j["tipo"] == "dtc"
    assert "DTC" in t and "DTS" in t and "Anexo IV" in t and "128/2022" in t
    assert "TEST_ Prefeitura de Curitiba" in t and "Auxiliar" in t and "01/02/2001" in t and "Curitiba," in t
    assert E["name"] and E["name"] in t
    c = E["cpf"]; assert c and (f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" in t), ("CPF não aparece", c)
    assert "_id" not in j
    assert DB.pedidos_orgao.find_one({"pid": j["pid"], "user_id": E["uid"]})


def test_pedido_ctc_parte():
    r = requests.post(f"{BASE}/pedidos-orgao", headers=E["cli"], json={"tipo": "ctc", "orgao": "TEST_ IPMC", "cargo": "Professor",
                                                                        "inicio": "01/03/2005", "fim": "atual", "cidade": "Curitiba", "parte_anos": "3"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    E["pos"].append(j["pid"])
    t = j["texto"]
    print(t)
    assert j["tipo"] == "ctc" and "CTC" in t and "somente 3 anos" in t and "fracionada" in t
    assert "Lei 8.213/1991" in t and "art. 94" in t and "Instituto de Previdência" in t


def test_pedido_ctc_sem_parte_todo_periodo():
    r = requests.post(f"{BASE}/pedidos-orgao", headers=E["cli"], json={"tipo": "ctc"}, timeout=30)
    assert r.status_code == 200, r.text
    E["pos"].append(r.json()["pid"])
    assert "todo o período" in r.json()["texto"] and "[nome do órgão" in r.json()["texto"]


@pytest.mark.parametrize("body", [{"tipo": "xyz"}, {}, {"tipo": "dtc", "orgao": "x" * 201}, {"tipo": "ctc", "parte_anos": "123456"}])
def test_pedido_invalido_422(body):
    r = requests.post(f"{BASE}/pedidos-orgao", headers=E["cli"], json=body, timeout=30)
    assert r.status_code == 422, (r.status_code, r.text[:200])


def test_pedido_sem_auth_401():
    r = requests.post(f"{BASE}/pedidos-orgao", json={"tipo": "dtc"}, timeout=30)
    assert r.status_code == 401


def test_pedido_docx_token_query():
    r = requests.get(f"{BASE}/pedidos-orgao/{E['dtc']}/docx", params={"token": E["tok"]}, timeout=30)
    assert r.status_code == 200, r.text[:200]
    assert "wordprocessingml" in r.headers.get("content-type", "")
    assert "pedido_dtc.docx" in r.headers.get("content-disposition", "")
    assert r.content[:2] == b"PK"
    import zipfile
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode()
    assert "DTC" in xml and "Anexo IV" in xml


def test_pedido_docx_outro_usuario_404():
    r = requests.get(f"{BASE}/pedidos-orgao/{E['dtc']}/docx", params={"token": E["adm_tok"]}, timeout=30)
    assert r.status_code == 404, r.status_code
    r = requests.get(f"{BASE}/pedidos-orgao/po_inexistente/docx", headers=E["cli"], timeout=30)
    assert r.status_code == 404
    r = requests.get(f"{BASE}/pedidos-orgao/{E['dtc']}/docx", timeout=30)
    assert r.status_code == 401
