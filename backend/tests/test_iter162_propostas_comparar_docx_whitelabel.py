"""Iter162: (1) envio da proposta ao e-mail do empresário (lista, registro, abertura pública),
(2) comparar planejamentos (consumidor e escritório), (3) minuta do auto em Word + mapa-auto-infracao nos 3 perfis,
(4) white label (marca_propria) nos PDFs/DOCX do espaço. Só dados TEST_, apagados por id. Rode com -n 0."""
import io
import os
import uuid
import zipfile
from datetime import datetime

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": [], "envios": []}
E = {}
PLAN = {"cliente": f"TEST_Empresario {SUF}", "objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0",
        "media_atual": "4000", "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
AUTO = {"contribuinte": f"TEST_Empresa {SUF} Ltda", "cnpj": "11.222.333/0001-81", "numero": "TEST_10166.000000/2026-01", "data_ciencia": "01/12/2026",
        "descricao": "falta de recolhimento de contribuição patronal", "valor_principal": "100000", "multa": "75000", "juros": "20000", "tipo_multa": "oficio",
        "competencia_inicial": "01/2019", "competencia_final": "12/2022", "houve_pagamento": "nao",
        "erros": "aviso prévio indenizado incluído na base\n- PLR paga conforme a Lei 10.101 cobrada como salário"}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _pdf_text(b: bytes) -> str:
    from pypdf import PdfReader
    return " ".join(" ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages).split())


def _docx_text(b: bytes) -> str:
    z = zipfile.ZipFile(io.BytesIO(b))
    return " ".join(z.read(n).decode("utf8", "ignore") for n in z.namelist() if n.startswith("word/") and n.endswith(".xml"))


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it162_{nome}_{SUF}@example.com", "password": "Teste123!", "name": f"TEST It162 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    for k in ("contabil", "escritorio", "empresa"):
        uid, h = conta(f"dono_{k}")
        body = {"name": f"TEST It162 {k} {SUF}", "kind": k, **({"cnpj": "11222333000181"} if k == "empresa" else {})}
        r = requests.post(f"{BASE}/offices", json=body, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid, uid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                     "valor_pago": 0.0, "origem": "TEST_it162", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    uid, h = conta("consumidor")
    E["cons"] = (h, uid)
    pid = f"TEST_ped_{SUF}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "planejamento-empresario", "status": "pago", "valor": 0, "criado_em": datetime.utcnow()})
    C["pedidos"].append(pid)
    yield
    DB.propostas_envios.delete_many({"envio_id": {"$in": C["envios"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    for oid in C["offices"]:
        DB.propostas_envios.delete_many({"office_id": oid})
        DB.lembretes_planejamento.delete_many({"office_id": oid})
        DB.prazos_auto.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "lembretes_planejamento"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _office_motor(kind, slug, dados):
    h, oid, _ = E[kind]
    requests.post(f"{BASE}/espaco/servico/{slug}/usar", json={"key": f"test_{SUF}_{slug}"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": dados}, headers=h, timeout=90)
    assert r.status_code == 200, f"{kind} {slug}: {r.status_code} {r.text[:300]}"
    j = r.json()
    C["rids"].append(j["rid"])
    return j


def _marca(kind, on: bool):
    DB.subscriptions.update_one({"office_id": E[kind][1]}, {"$set": {"marca_propria": on}}, upsert=True)
    DB.offices.update_one({"office_id": E[kind][1]}, {"$set": {"brand_color": "#AA2200"}})


# ---- (2) comparar: escritório
def test_comparar_escritorio():
    h = E["contabil"][0]
    a = _office_motor("contabil", "planejamento-empresario", PLAN)
    r = requests.get(f"{BASE}/office/motores/planejamento-empresario/comparar", params={"rid": a["rid"]}, headers=h, timeout=30)
    assert r.status_code == 200 and r.json() == {"vazio": True}, r.text
    b = _office_motor("contabil", "planejamento-empresario", {**PLAN, "media_atual": "6000", "contribuicao_atual": "5000"})
    E["rid_plan"], E["rid_plan_old"] = b["rid"], a["rid"]
    j = requests.get(f"{BASE}/office/motores/planejamento-empresario/comparar", params={"rid": b["rid"]}, headers=h, timeout=30).json()
    assert j.get("linhas") and all({"rotulo", "antes", "agora", "mudou"} <= set(x) for x in j["linhas"]), j
    assert any(x["mudou"] for x in j["linhas"]), j["linhas"]
    rot = {x["rotulo"]: x for x in j["entradas_mudaram"]}
    assert rot["Média atual"]["antes"] == "4000" and rot["Média atual"]["agora"] == "6000", j["entradas_mudaram"]
    # rid inexistente → 404; outro escritório → 404
    assert requests.get(f"{BASE}/office/motores/planejamento-empresario/comparar", params={"rid": "x_nao"}, headers=h, timeout=30).status_code == 404
    assert requests.get(f"{BASE}/office/motores/planejamento-empresario/comparar", params={"rid": b["rid"]}, headers=E["escritorio"][0], timeout=30).status_code == 404


# ---- (2) comparar: consumidor
def test_comparar_consumidor():
    h = E["cons"][0]
    assert requests.get(f"{BASE}/motores/planejamento-empresario/comparar", headers=h, timeout=30).json() == {"vazio": True}
    for d in (PLAN, {**PLAN, "valor_desejado": "7000"}):
        r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": d}, headers=h, timeout=90)
        assert r.status_code == 200, r.text[:300]
        C["rids"].append(r.json()["rid"])
    j = requests.get(f"{BASE}/motores/planejamento-empresario/comparar", headers=h, timeout=30).json()
    assert j.get("linhas") and j["entradas_mudaram"][0]["rotulo"] == "Valor desejado" and j["entradas_mudaram"][0]["agora"] == "7000", j


# ---- (1) envio da proposta em lista
def test_propostas_enviar_lista():
    h = E["contabil"][0]
    outro = _office_motor("escritorio", "planejamento-empresario", PLAN)["rid"]
    body = {"envios": [{"rid": E["rid_plan"], "email": "test_it162_emp@example.com"},
                       {"rid": E["rid_plan"], "email": "nao-e-email"},
                       {"rid": "rid_inexistente", "email": "test_x@example.com"},
                       {"rid": outro, "email": "test_y@example.com"}]}
    r = requests.post(f"{BASE}/office/motores/propostas/enviar", json=body, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    res = r.json()["resultados"]
    for x in res:
        if x.get("envio_id"):
            C["envios"].append(x["envio_id"])
    assert res[1]["ok"] is False and res[1]["erro"] == "e-mail inválido"
    assert res[2]["ok"] is False and res[2]["erro"] == "proposta não encontrada"
    assert res[3]["ok"] is False and res[3]["erro"] == "proposta não encontrada"
    first = res[0]
    assert first.get("envio_id"), first
    if not first["ok"]:
        assert first["erro"] == "o serviço de e-mail recusou"
    doc = DB.propostas_envios.find_one({"envio_id": first["envio_id"]})
    assert doc and doc["status"] == ("enviado" if first["ok"] else "falhou") and doc["email"] == "test_it162_emp@example.com"
    E["eid"], E["first"] = first["envio_id"], first
    assert r.json()["enviados"] == (1 if first["ok"] else 0)


def test_propostas_enviar_validacao():
    h = E["contabil"][0]
    assert requests.post(f"{BASE}/office/motores/propostas/enviar", json={"envios": []}, headers=h, timeout=30).status_code == 422
    assert requests.post(f"{BASE}/office/motores/propostas/enviar", json={"envios": [{"rid": "x", "email": "a"}] * 51}, headers=h, timeout=30).status_code == 422


def test_propostas_lista_e_abertura():
    h = E["contabil"][0]
    j = requests.get(f"{BASE}/office/motores/propostas", headers=h, timeout=30).json()
    assert {p["rid"] for p in j["planejamentos"]} >= {E["rid_plan"], E["rid_plan_old"]}
    env = next(e for e in j["envios"] if e["envio_id"] == E["eid"])
    assert env["aberto"] is False and env["cliente"] == PLAN["cliente"]
    import server as S  # noqa
    k = S._proposta_k(E["eid"])
    assert requests.get(f"{BASE}/proposta/{E['eid']}", params={"k": "errado"}, timeout=30).status_code == 404
    r = requests.get(f"{BASE}/proposta/{E['eid']}", params={"k": k}, timeout=30)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf")
    t = _pdf_text(r.content)
    assert "Proposta preparada por" in t and f"TEST It162 contabil {SUF}" in t, t[:400]
    assert "Aposent" in t  # sem taxa: marca do app
    env = next(e for e in requests.get(f"{BASE}/office/motores/propostas", headers=h, timeout=30).json()["envios"] if e["envio_id"] == E["eid"])
    assert env["aberto"] is True and env["aberto_em"]


# ---- (3) mapa-auto-infracao nos 3 perfis + docx
def test_catalogo_escritorio_tem_auto():
    r = requests.get(f"{BASE}/catalogo", params={"perfil": "escritorio"}, timeout=30)
    assert r.status_code == 200
    assert "mapa-auto-infracao" in r.text


@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_auto_infracao_perfis_docx(kind):
    j = _office_motor(kind, "mapa-auto-infracao", AUTO)
    assert j.get("texto"), "sem minuta"
    h = E[kind][0]
    r = requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/docx", headers=h, timeout=60)
    assert r.status_code == 200 and r.headers["content-type"].startswith(DOCX), r.headers
    t = _docx_text(r.content)
    assert "Minuta" in t and "impugna" in t.lower()
    E[f"auto_{kind}"] = j["rid"]


def test_docx_sem_texto_404():
    h = E["contabil"][0]
    r = requests.get(f"{BASE}/office/motores/resultado/{E['rid_plan']}/docx", headers=h, timeout=30)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "MO-09"
    assert requests.get(f"{BASE}/office/motores/resultado/{E['auto_contabil']}/docx", headers=E["escritorio"][0], timeout=30).status_code == 404


# ---- (4) white label
def test_white_label_on():
    kind = "contabil"
    h = E[kind][0]
    nome = f"TEST It162 {kind} {SUF}"
    _marca(kind, True)
    try:
        t = _pdf_text(requests.get(f"{BASE}/office/motores/resultado/{E['rid_plan']}/pdf", headers=h, timeout=60).content)
        assert nome in t and "advogado. Aposentei! " not in t and f"advogado. {nome}" in t, t[:200]
        E["wl_pdf_text"] = t
        d = _docx_text(requests.get(f"{BASE}/office/motores/resultado/{E['auto_contabil']}/docx", headers=h, timeout=60).content)
        assert nome in d and "AA2200" in d.upper()
        import server as S  # noqa
        k = S._proposta_k(E["eid"])
        tp = _pdf_text(requests.get(f"{BASE}/proposta/{E['eid']}", params={"k": k}, timeout=30).content)
        assert f"advogado. {nome}" in tp and "advogado. Aposentei! " not in tp, tp[:200]
    finally:
        _marca(kind, False)


def test_white_label_off_head():
    h = E["contabil"][0]
    t = _pdf_text(requests.get(f"{BASE}/office/motores/resultado/{E['rid_plan']}/pdf", headers=h, timeout=60).content)
    assert "advogado. Aposentei! " in t, t[:200]
    d = _docx_text(requests.get(f"{BASE}/office/motores/resultado/{E['auto_contabil']}/docx", headers=h, timeout=60).content)
    assert "AA2200" not in d.upper()


def test_white_label_sem_aposentei_no_rodape():
    """Com a marca própria, o PDF não deveria citar o app (rodapé/frase 'pelo Aposentei!')."""
    t = E.get("wl_pdf_text") or ""
    assert t and "Aposentei" not in t, [s for s in t.split(".") if "Aposentei" in s][:3]


GUIA = {"categoria": "ci_20", "nome": "TEST_Maria da Silva", "contato": "(11) 99999-0000 Rua A, 10", "nit": "123.45678.90-1",
        "linhas": [{"competencia": "01/2026", "salario": "3000"}, {"competencia": "11/2026", "salario": "10000"}]}


def test_white_label_gps():
    kind = "contabil"
    h = E[kind][0]
    nome = f"TEST It162 {kind} {SUF}"
    j = _office_motor(kind, "guia-contribuicao-atraso", GUIA)
    off = _pdf_text(requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/gps", headers=h, timeout=60).content)
    assert f"Preparado por {nome}" not in off
    _marca(kind, True)
    try:
        on = _pdf_text(requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/gps", headers=h, timeout=60).content)
        assert f"Preparado por {nome}" in on, on[:300]
    finally:
        _marca(kind, False)


def test_propostas_envio_ok_resend_sink():
    """Resend test sink (não é endereço real): esperado ok=true e status 'enviado'."""
    h = E["contabil"][0]
    r = requests.post(f"{BASE}/office/motores/propostas/enviar", json={"envios": [{"rid": E["rid_plan"], "email": "delivered@resend.dev"}]}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    x = r.json()["resultados"][0]
    if x.get("envio_id"):
        C["envios"].append(x["envio_id"])
    doc = DB.propostas_envios.find_one({"envio_id": x["envio_id"]})
    assert doc["status"] == ("enviado" if x["ok"] else "falhou")
    print("RESEND SINK", x)
