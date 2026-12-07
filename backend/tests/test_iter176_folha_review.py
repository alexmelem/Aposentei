"""Iter176 (T1 review): adicional da folha (402/403, pedido, pagamento), documentos Receita/contábil (débito=crédito), folha recorrente, envio ao cliente, férias."""
import asyncio
import csv
import io
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
import requests
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["c"] = _office("contabil")          # recorrente + folha ativa
    S["rec"] = _office("contabil")        # recorrente sem folha
    seed.db.subscriptions.update_one({"office_id": S["rec"]["oid"]}, {"$unset": {"folha": 1}})
    S["esc"] = _office("escritorio")
    yield
    for k in ("c", "rec", "esc"):
        o = S[k]
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "subscriptions", "offices", "office_members",
                    "credit_grants", "cobranca_avisos", "billing_orders"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})


def H(k="c"):
    return {**S[k]["h"], "X-Office-Id": S[k]["oid"]}


def pdf_text(content: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)


# Adicional: bloqueios
@pytest.mark.parametrize("path", ["/folha/painel", "/folha/empresas"])
def test_sem_adicional_402(path):
    r = requests.get(f"{BASE}{path}", headers=H("rec"), timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "folha_adicional", r.text


def test_escritorio_403():
    r = requests.get(f"{BASE}/folha/painel", headers=H("esc"), timeout=30)
    assert r.status_code == 403, r.text


def test_folha_vencida_status_402():
    o = _office("contabil")
    try:
        seed.db.subscriptions.update_one({"office_id": o["oid"]}, {"$set": {"status": "cancelada"}})
        r = requests.get(f"{BASE}/folha/empresas", headers=o["h"], timeout=30)
        assert r.status_code == 402, r.text
    finally:
        for col in ("subscriptions", "offices", "office_members", "credit_grants"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})


# Pedido do adicional
def test_pedido_folha_ja_ativa():
    r = requests.post(f"{BASE}/office/billing/orders", json={"folha": True, "forma": "PIX"}, headers=H("c"), timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "folha_ja_ativa", r.text


def test_pedido_folha_escritorio():
    r = requests.post(f"{BASE}/office/billing/orders", json={"folha": True, "forma": "PIX"}, headers=H("esc"), timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "folha_so_contador_empresa", r.text


def test_pedido_e_pagamento_liga_folha():
    r = requests.post(f"{BASE}/office/billing/orders", json={"folha": True, "forma": "PIX"}, headers=H("rec"), timeout=60)
    assert r.status_code == 200, r.text
    o = r.json()
    it = [i for i in o["itens"] if i["codigo"] == "folha"]
    assert len(it) == 1 and it[0]["valor"] == 100.0 and o["total"] == 100.0, o
    u = requests.get(f"{BASE}/office/uso", headers=H("rec"), timeout=30).json()
    assert u["folha"] == {"ativa": False, "preco": 100.0, "disponivel": True}, u
    import cobranca
    from motor.motor_asyncio import AsyncIOMotorClient
    import os
    async def pay():
        cl = AsyncIOMotorClient(os.environ["MONGO_URL"])
        try:
            return await cobranca.pagar_pedido(cl[os.environ["DB_NAME"]], o["order_id"])
        finally:
            cl.close()
    asyncio.run(pay())
    sub = seed.db.subscriptions.find_one({"office_id": S["rec"]["oid"]})
    assert (sub.get("folha") or {}).get("ativa") is True, sub
    u = requests.get(f"{BASE}/office/uso", headers=H("rec"), timeout=30).json()
    assert u["folha"]["ativa"] is True
    b = requests.get(f"{BASE}/office/billing", headers=H("rec"), timeout=30)
    assert b.status_code == 200 and "folha" in b.text, b.text[:300]
    assert requests.get(f"{BASE}/folha/painel", headers=H("rec"), timeout=30).status_code == 200


# Fluxo: lançamentos, fechamento sem uso, documentos
def test_fluxo_documentos():
    e = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Mercado", "cnpj": "11222333000181", "regime": "geral", "rat_pct": 3}, headers=H(), timeout=30).json()
    S["eid"] = eid = e["empresa_id"]
    adm = (date.today() - timedelta(days=400)).isoformat()
    fa = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana", "admissao": adm, "salario": 4000, "vt": True, "email": "delivered+ana@resend.dev"}, headers=H(), timeout=30).json()
    fb = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Bruno", "admissao": adm, "salario": 2200}, headers=H(), timeout=30).json()
    S["fa"], S["fb"] = fa["func_id"], fb["func_id"]
    url = S["url"] = f"{BASE}/folha/empresas/{eid}/competencias/2026-09"
    lanc = {fa["func_id"]: {"he50": 10, "outros_descontos": 80, "insalubridade_pct": 20}, fb["func_id"]: {"periculosidade": True, "faltas_dias": 1, "outros_proventos": 150}}
    assert requests.put(url, json={"lancamentos": lanc}, headers=H(), timeout=30).status_code == 200
    usos0 = seed.db.consumos.count_documents({"office_id": S["c"]["oid"]})
    assert requests.post(f"{url}/status", params={"status": "fechada"}, headers=H(), timeout=30).status_code == 200
    assert seed.db.consumos.count_documents({"office_id": S["c"]["oid"]}) == usos0, "fechar a folha consumiu uso"
    c = requests.get(url, headers=H(), timeout=30).json()
    S["tot"] = t = c["calculo"]["totais"]
    # CSV: partidas dobradas e valores batem com os totais
    r = requests.get(f"{url}/pdf/contabil_csv", params={"token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200
    rows = list(csv.DictReader(io.StringIO(r.text.lstrip("\ufeff")), delimiter=";"))
    assert list(rows[0].keys()) == ["Data", "Conta débito", "Conta crédito", "Valor", "Histórico"]
    val = lambda x: float(x["Valor"].replace(",", "."))
    deb, cred = {}, {}
    for x in rows:
        deb[x["Conta débito"]] = deb.get(x["Conta débito"], 0) + val(x)
        cred[x["Conta crédito"]] = cred.get(x["Conta crédito"], 0) + val(x)
    assert round(sum(deb.values()), 2) == round(sum(cred.values()), 2)
    sp = "2.1.3.01 Salários a pagar"
    assert round(cred[sp] - deb[sp], 2) == t["liquido"], (cred[sp], deb[sp], t)
    assert round(cred["2.1.4.01 INSS a recolher"], 2) == round(t["inss_segurados"] + t["inss_patronal"], 2)
    assert round(cred["2.1.4.03 FGTS a recolher"], 2) == t["fgts"]
    assert rows[0]["Data"] == "30/09/2026"
    # Receita: códigos e totais
    r = requests.get(f"{url}/pdf/receita", params={"token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    txt = pdf_text(r.content)
    for cod in ("1082", "1138", "1646", "0561", "FGTS"):
        assert cod in txt, cod
    import folha as fp
    rec = fp.receita(c["calculo"], e)
    assert round(sum(x["valor"] for x in rec), 2) == t["dctfweb"], (rec, t)
    r = requests.get(f"{url}/pdf/contabil", params={"token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and "Diário" in pdf_text(r.content)


def test_recorrente_fixos():
    n = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-10", headers=H(), timeout=30).json()
    assert n["lancamentos"][S["fa"]] == {"outros_descontos": 80, "insalubridade_pct": 20}, n["lancamentos"]
    assert n["lancamentos"][S["fb"]] == {"periculosidade": True, "outros_proventos": 150}, n["lancamentos"]
    assert n["copiado_de"] == "2026-09" and n["comp_anterior"] == "2026-09" and n["sugestao"][S["fa"]]["he50"] == 10


def test_enviar_e_links():
    eid = S["eid"]
    assert requests.put(f"{BASE}/folha/empresas/{eid}/email", json={"email": "Delivered+Cliente@resend.dev"}, headers=H(), timeout=30).status_code == 200
    r = requests.post(f"{S['url']}/enviar", json={"funcionarios": True}, headers=H(), timeout=90)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["para"] == "delivered+cliente@resend.dev" and d["funcionarios"] == 1, d
    links = list(seed.db.folha_links.find({"office_id": S["c"]["oid"], "empresa_id": eid}))
    assert {l["tipo"] for l in links if not l.get("func_id")} == {"resumo", "holerites", "guias", "receita", "contabil", "contabil_csv"}
    pessoal = [l for l in links if l.get("func_id")]
    assert len(pessoal) == 1 and pessoal[0]["func_id"] == S["fa"]
    r = requests.get(f"{BASE}/folha/doc/{pessoal[0]['token']}", timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    txt = pdf_text(r.content)
    assert "TEST_ Ana" in txt and "TEST_ Bruno" not in txt, "holerite pessoal vaza outros funcionários"
    for l in links:
        if not l.get("func_id"):
            assert requests.get(f"{BASE}/folha/doc/{l['token']}", timeout=30).status_code == 200, l["tipo"]
    assert requests.get(f"{BASE}/folha/doc/invalido_{uuid.uuid4().hex}", timeout=30).status_code == 404
    comp = seed.db.folha_competencias.find_one({"office_id": S["c"]["oid"], "competencia": "2026-09"})
    assert comp["envio"]["para"] == "delivered+cliente@resend.dev"


def test_enviar_email_invalido_422():
    r = requests.post(f"{S['url']}/enviar", json={"email": "nao-e-email"}, headers=H(), timeout=30)
    assert r.status_code == 422


# Férias
def test_ferias_alerta_e_quitacao():
    eid = S["eid"]
    adm = (date.today() - timedelta(days=700)).isoformat()
    f = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Caio", "admissao": adm, "salario": 2500}, headers=H(), timeout=30).json()
    fid = f["func_id"]
    al = [a for a in requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30).json()["ferias"] if a["func_id"] == fid]
    assert al and 0 <= al[0]["dias_para_limite"] <= 60 and al[0]["periodos_vencidos"] >= 1
    ini = (date.today() + timedelta(days=35)).isoformat()
    r = requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/ferias", params={"inicio": ini, "pdf": "true", "token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    q1 = seed.db.folha_funcionarios.find_one({"func_id": fid})["ferias_quitadas_ate"]
    assert q1 == (date.fromisoformat(adm) + timedelta(days=364)).isoformat() or q1[:4] == str(date.fromisoformat(adm).year + 1)
    al = [a for a in requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30).json()["ferias"] if a["func_id"] == fid]
    assert not al, "alerta continua depois de conceder as férias"
    S["fid_caio"], S["q1"], S["ini"] = fid, q1, ini


def test_ferias_pdf_reemitido_nao_pula_periodo():
    """Baixar o mesmo recibo de férias de novo não deveria quitar o período seguinte."""
    fid = S["fid_caio"]
    requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{fid}/ferias", params={"inicio": S["ini"], "pdf": "true", "token": S["c"]["tok"]}, timeout=30)
    q2 = seed.db.folha_funcionarios.find_one({"func_id": fid})["ferias_quitadas_ate"]
    assert q2 == S["q1"], f"reemissão avançou ferias_quitadas_ate de {S['q1']} para {q2}"
