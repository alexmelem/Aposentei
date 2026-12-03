"""Iteration 103: Etapa 7 (cobrança) + Etapa 14 (conflito/encaminhamento) + avisos de integridade, via URL pública."""
import io
import json
import os
import uuid
import zipfile

import pytest
import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l and not l.startswith("#"))
BASE = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/") + "/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
MOTIVO = "Analisamos o vínculo e não há atuação simultânea para as duas partes neste período."
S = {}


def _signup(tag):
    email = f"test_it103_{tag}_{uuid.uuid4().hex[:6]}@example.org"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Senha12345!", "name": f"TEST It103 {tag}", "phone": "11987654321", "accept_terms": True})
    assert r.status_code == 200, r.text
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["owner_email"], h = _signup("own")
    oid = requests.post(f"{BASE}/offices", json={"name": "TEST It103", "kind": "escritorio"}, headers=h).json()["office_id"]
    S["oid"], S["h"] = oid, {**h, "X-Office-Id": oid}
    S["admin"] = _login("equipe@inssfacil.com", "EquipeINSS2026")
    yield
    for c in ("artifact_versions", "artifacts", "case_events", "office_cases", "office_members", "case_parties", "share_consents", "share_links", "credit_grants",
              "consumos", "invoice_lines", "billing_orders", "subscriptions", "office_ai_history", "conflict_log", "offices", "read_log"):
        DB[c].delete_many({"office_id": oid})
    DB.case_heads.delete_one({"_id": f"conf:{oid}"})
    for e in (S.get("owner_email"), S.get("apoio_email")):
        if e:
            DB.users.delete_one({"email": e})


# ---- Etapa 7: cobrança
class TestBilling:
    def test_welcome_once(self):
        a = requests.get(f"{BASE}/office/billing", headers=S["h"])
        assert a.status_code == 200, a.text
        b = requests.get(f"{BASE}/office/billing", headers=S["h"]).json()
        assert a.json()["saldo"]["total"] == 10 and b["saldo"]["total"] == 10
        assert b["saldo"]["por_tipo"]["boas_vindas"] == 10

    def test_consume_idempotent(self):
        k = f"TEST_{uuid.uuid4().hex}"
        r1 = requests.post(f"{BASE}/office/billing/consume", json={"key": k, "servico": "simulacao-aposentadoria"}, headers=S["h"])
        r2 = requests.post(f"{BASE}/office/billing/consume", json={"key": k, "servico": "simulacao-aposentadoria"}, headers=S["h"])
        assert r1.status_code == 200 and r1.json()["status"] == "debitado" and r1.json()["repetido"] is False
        assert r2.status_code == 200 and r2.json()["repetido"] is True
        assert requests.get(f"{BASE}/office/billing", headers=S["h"]).json()["saldo"]["total"] == 8
        S["consumo_key"] = k

    def test_draft_does_not_consume(self):
        r = requests.post(f"{BASE}/office/billing/consume", json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "acao-justica", "rascunho": True}, headers=S["h"])
        assert r.status_code == 200 and r.json()["creditos"] == 0 and r.json()["status"] == "rascunho"
        assert requests.get(f"{BASE}/office/billing", headers=S["h"]).json()["saldo"]["total"] == 8

    def test_insufficient_balance_no_debit(self):
        for _ in range(2):  # 8 -> 4 -> 0
            assert requests.post(f"{BASE}/office/billing/consume", json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "acao-justica"}, headers=S["h"]).status_code == 200
        r = requests.post(f"{BASE}/office/billing/consume", json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "simulacao-aposentadoria"}, headers=S["h"])
        assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente"
        assert requests.get(f"{BASE}/office/billing", headers=S["h"]).json()["saldo"]["total"] == 0

    def test_apoio_forbidden(self):
        S["apoio_email"], ah = _signup("apo")
        tok = requests.post(f"{BASE}/office/invites", json={"email": S["apoio_email"], "role": "apoio"}, headers=S["h"]).json()["invite_token"]
        assert requests.post(f"{BASE}/offices/invites/{tok}/accept", headers=ah).status_code == 200
        S["ah"] = {**ah, "X-Office-Id": S["oid"]}
        r = requests.post(f"{BASE}/office/billing/consume", json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "simulacao-aposentadoria"}, headers=S["ah"])
        assert r.status_code == 403

    def test_ai_without_subscription_402(self):
        r = requests.post(f"{BASE}/office/ai/ask", json={"pergunta": "O que é carência?"}, headers=S["h"])
        assert r.status_code == 402 and r.json()["detail"] == "franquia_esgotada"

    def test_order_and_manual_paid(self):
        r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "escritorio", "ia": True, "pacote_creditos": 10}, headers=S["h"])
        assert r.status_code == 200, r.text
        o = r.json()
        assert o["status"] == "aguardando_pagamento"
        assert [i["tipo"] for i in o["itens"]] == ["plano", "taxa", "pacote"]
        S["order_id"] = o["order_id"]
        assert requests.get(f"{BASE}/office/billing", headers=S["h"]).json()["saldo"]["total"] == 0  # só entra com pagamento
        p1 = requests.post(f"{BASE}/admin/billing/orders/{o['order_id']}/paid", headers=S["admin"])
        p2 = requests.post(f"{BASE}/admin/billing/orders/{o['order_id']}/paid", headers=S["admin"])
        assert p1.status_code == 200 and p2.status_code == 200
        b = requests.get(f"{BASE}/office/billing", headers=S["h"]).json()
        assert b["saldo"]["por_tipo"]["plano"] == 50 and b["saldo"]["por_tipo"]["pacote"] == 10, b["saldo"]["por_tipo"]
        lines = [ln for c in b["fatura"]["ciclos"] for ln in c["linhas"]]
        assert sorted(ln["tipo"] for ln in lines) == ["pacote", "plano", "taxa"], lines
        S["pacote_grant"] = next(g["grant_id"] for g in b["saldo"]["concessoes"] if g["tipo"] == "pacote")

    def test_admin_paid_404_and_client_forbidden(self):
        assert requests.post(f"{BASE}/admin/billing/orders/bo_nao_existe/paid", headers=S["admin"]).status_code == 404
        assert requests.post(f"{BASE}/admin/billing/orders/{S['order_id']}/paid", headers=S["h"]).status_code in (401, 403)

    def test_refund_negative_result_400(self):
        r = requests.post(f"{BASE}/office/billing/refunds", json={"motivo": "resultado_negativo"}, headers=S["h"])
        assert r.status_code == 400

    def test_refund_desistencia_once(self):
        r1 = requests.post(f"{BASE}/office/billing/refunds", json={"motivo": "desistencia", "grant_id": S["pacote_grant"]}, headers=S["h"])
        assert r1.status_code == 200, r1.text
        j = r1.json()
        assert j["valor"] > 0 and j["linha"]["valor"] < 0 and j["linha"]["tipo"] == "estorno" and j["repetido"] is False
        r2 = requests.post(f"{BASE}/office/billing/refunds", json={"motivo": "desistencia", "grant_id": S["pacote_grant"]}, headers=S["h"]).json()
        assert r2["repetido"] is True
        b = requests.get(f"{BASE}/office/billing", headers=S["h"]).json()
        est = [ln for c in b["fatura"]["ciclos"] for ln in c["linhas"] if ln["tipo"] == "estorno"]
        assert len(est) == 1 and b["saldo"]["por_tipo"]["pacote"] == 0

    def test_ai_with_paid_subscription(self):
        r = requests.post(f"{BASE}/office/ai/ask", json={"pergunta": "Em uma frase: o que é carência no INSS?"}, headers=S["h"], timeout=90)
        assert r.status_code == 200, r.text
        assert r.json()["resposta"]
        h = requests.get(f"{BASE}/office/ai/history", headers=S["h"]).json()
        assert h["franquia"]["restante"] == 149 and len(h["historico"]) == 1


# ---- Etapa 14: conflito e encaminhamento
def _case(title):
    r = requests.post(f"{BASE}/office/cases", json={"title": title}, headers=S["h"])
    assert r.status_code == 200, r.text
    return r.json()["case_id"]


class TestConflict:
    def test_confirmed_blocks(self):
        a, b = _case("TEST_A"), _case("TEST_B")
        assert requests.post(f"{BASE}/office/cases/{a}/parties", json={"documento": "11.222.333/0001-81", "papel": "cliente", "inicio": "2020-01-01"}, headers=S["h"]).status_code == 200
        r = requests.post(f"{BASE}/office/cases/{b}/parties", json={"documento": "11.222.333/0002-62", "papel": "parte_contraria", "inicio": "2021-01-01", "fim": "2022-01-01"}, headers=S["h"])
        assert r.status_code == 200 and r.json()["conflito"]["tipo"] == "confirmado"
        assert requests.get(f"{BASE}/office/cases/{b}", headers=S["h"]).status_code == 423
        assert requests.post(f"{BASE}/office/cases/{b}/versions", json={"artifact_type": "calculo", "content": {"x": 1}, "norm_version": "v1"}, headers=S["h"]).status_code == 423
        assert requests.get(f"{BASE}/office/cases/{b}/export", headers=S["h"]).status_code == 423
        c = requests.get(f"{BASE}/office/cases/{b}/conflito", headers=S["h"]).json()
        assert "seguir" not in c["decisoes_permitidas"]
        assert requests.post(f"{BASE}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": MOTIVO}, headers=S["h"]).status_code == 409
        S["case_conf"] = b

    def test_potential_requires_decision(self):
        a, b = _case("TEST_C"), _case("TEST_D")
        requests.post(f"{BASE}/office/cases/{a}/parties", json={"documento": "44555666000199", "papel": "cliente", "grupo": "TEST Grupo X"}, headers=S["h"])
        r = requests.post(f"{BASE}/office/cases/{b}/parties", json={"documento": "77888999000155", "papel": "parte_contraria", "grupo": "test grupo x"}, headers=S["h"])
        assert r.json()["conflito"]["tipo"] == "potencial"
        assert requests.get(f"{BASE}/office/cases/{b}", headers=S["h"]).status_code == 423
        short = requests.post(f"{BASE}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": "curto demais"}, headers=S["h"])
        assert short.status_code == 422
        ok = requests.post(f"{BASE}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": MOTIVO}, headers=S["h"])
        assert ok.status_code == 200 and ok.json()["seq"] >= 1
        assert requests.get(f"{BASE}/office/cases/{b}", headers=S["h"]).status_code == 200
        S["case_pot"] = b

    def test_verify_and_tamper(self):
        v = requests.get(f"{BASE}/office/conflicts/verify", headers=S["h"]).json()
        assert v["estado"] == "integro" and v["conferidos"] >= 1
        aud = requests.get(f"{BASE}/office/conflicts/audit", headers=S["h"])
        assert aud.status_code == 200 and len(aud.json()["registros"]) >= 1
        assert requests.get(f"{BASE}/office/conflicts/audit", headers=S["ah"]).status_code == 403
        DB.conflict_log.update_one({"office_id": S["oid"], "seq": 1}, {"$set": {"motivo": "ALTERADO " + MOTIVO}})
        v2 = requests.get(f"{BASE}/office/conflicts/verify", headers=S["h"]).json()
        assert v2["estado"] == "adulterado" and any(a["tipo"] == "hash_divergente" for a in v2["achados"])
        DB.conflict_log.update_one({"office_id": S["oid"], "seq": 1}, {"$set": {"motivo": MOTIVO}})

    def test_package_share_import(self):
        cid = _case("TEST_Pacote")
        assert requests.post(f"{BASE}/office/cases/{cid}/versions", json={"artifact_type": "calculo", "content": {"rmi": 1234.5}, "memory": {"passos": [1]}, "norm_version": "EC103"}, headers=S["h"]).status_code == 200
        nc = requests.post(f"{BASE}/office/cases/{cid}/consent", json={"titular_nome": "TEST Titular", "destinatario": "Escritório Y", "finalidade": "Encaminhar o caso ao parceiro", "aceite": False}, headers=S["h"])
        assert nc.status_code == 400
        con = requests.post(f"{BASE}/office/cases/{cid}/consent", json={"titular_nome": "TEST Titular", "destinatario": "Escritório Y", "finalidade": "Encaminhar o caso ao parceiro", "aceite": True}, headers=S["h"])
        assert con.status_code == 200
        pk = requests.post(f"{BASE}/office/cases/{cid}/package", json={"consent_id": con.json()["consent_id"]}, headers=S["h"])
        assert pk.status_code == 200, pk.text
        tok = pk.json()["token"]
        d1 = requests.get(f"{BASE}/share/{tok}")
        assert d1.status_code == 200 and d1.content[:2] == b"PK"
        assert requests.get(f"{BASE}/share/{tok}").status_code == 404
        imp = requests.post(f"{BASE}/office/import", files={"file": ("p.zip", d1.content, "application/zip")}, headers=S["h"])
        assert imp.status_code == 200, imp.text
        vs = imp.json()["versoes"]
        assert len(vs) == 1 and vs[0]["origem"] and vs[0]["version"] == 1
        # zip com hash alterado
        src = zipfile.ZipFile(io.BytesIO(d1.content))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for n in src.namelist():
                b = src.read(n)
                if n.startswith("artefatos/"):
                    b = b.replace(b"1234.5", b"9999.9")
                z.writestr(n, b)
        bad = requests.post(f"{BASE}/office/import", files={"file": ("p.zip", out.getvalue(), "application/zip")}, headers=S["h"])
        assert bad.status_code == 422 and "hash_divergente" in json.dumps(bad.json())
        assert requests.post(f"{BASE}/office/import", files={"file": ("p.zip", d1.content, "application/zip")}, headers=S["ah"]).status_code == 403


# ---- Avisos de integridade (permissão)
def test_integrity_alerts_permissions():
    cli = _login("teste@inssfacil.com", "teste123")
    assert requests.get(f"{BASE}/admin/integrity/alerts", headers=cli).status_code == 403
    r = requests.get(f"{BASE}/admin/integrity/alerts", headers=S["admin"])
    assert r.status_code == 200 and "alerts" in r.json() and "runs" in r.json()
    assert requests.post(f"{BASE}/admin/integrity/alerts/nao_existe/resolve", headers=S["admin"]).status_code == 404
