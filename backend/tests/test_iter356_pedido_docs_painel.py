# Iter356: Pedido de documentos (escritório marca kinds) + painel do cliente (pedidos, nota, andamento) — escopo e notificação
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _user(tag, perfil):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i356{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i356 {tag}", "role": "patient", "created_at": now,
                         **({"perfil_inicial": perfil} if perfil else {}), "terms_ack_at": now, "terms_ack_version": "2026-11-v7",
                         "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def ctx():
    d = {"users": [], "offices": [], "docs": [], "cases": []}
    for k in ("A", "B"):
        uid, h = _user(f"esc{k}", "escritorio")
        r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i356 Escritorio {k}", "kind": "escritorio"}, timeout=30)
        assert r.status_code == 200, r.text
        d["users"].append(uid)
        d["offices"].append(r.json()["office_id"])
        d[f"h{k}"] = h
    d["oid"] = d["offices"][0]
    d["cli"] = requests.post(f"{API}/office/clients", headers=d["hA"], json={"name": "TEST_i356 Cliente", "contact": "(11) 98888-1111"}, timeout=30).json()["client_id"]
    for k in ("cons", "outro"):
        uid, h = _user(k, None)
        d["users"].append(uid)
        d[f"u_{k}"], d[f"h_{k}"] = uid, h
    yield d
    for oid in d["offices"]:
        for col in ("office_clients", "office_members", "office_cases", "convites_cliente", "transferencias", "case_events", "subscriptions", "consumos"):
            db[col].delete_many({"office_id": oid})
        db.casos_trilhas.delete_many({"chave": f"o:{oid}"})
        db.offices.delete_one({"office_id": oid})
    for doc_id in d["docs"]:
        db.documents.delete_one({"doc_id": doc_id})
    for uid in d["users"]:
        db.transferencias.delete_many({"user_id": uid})
        db.notifications.delete_many({"user_id": uid})
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


class TestPedidoDocs:
    def test_ver_antes_aceite(self, ctx):
        r = requests.get(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["vinculado"] is False and j["pedidos"] == [] and j["nota"] == ""
        kinds = [o["kind"] for o in j["opcoes"]]
        assert "rg" in kinds and "cnis" in kinds and len(kinds) == 21
        assert all(o["label"] for o in j["opcoes"])

    def test_salvar_antes_aceite_409(self, ctx):
        r = requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], json={"kinds": ["rg"], "nota": "x"}, timeout=30)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "PD-01"

    def test_outro_escritorio_404(self, ctx):
        assert requests.get(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hB"], timeout=30).status_code == 404
        r = requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hB"], json={"kinds": ["rg"]}, timeout=30)
        assert r.status_code in (404, 409), r.text

    def test_sem_login_401(self, ctx):
        assert requests.get(f"{API}/office/clients/{ctx['cli']}/pedido-docs", timeout=30).status_code == 401
        assert requests.get(f"{API}/app/cliente/painel", timeout=30).status_code == 401

    def test_aceite_convite(self, ctx):
        r = requests.post(f"{API}/office/clients/{ctx['cli']}/convite", headers=ctx["hA"], timeout=30)
        assert r.status_code == 200, r.text
        tok = r.json()["link"].rsplit("/", 1)[1]
        r = requests.post(f"{API}/convite-cliente/{tok}/aceitar", headers=ctx["h_cons"], timeout=30)
        assert r.status_code == 200, r.text
        j = requests.get(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], timeout=30).json()
        assert j["vinculado"] is True and j["pedidos"] == []

    def test_salvar_filtra_invalidos_e_notifica(self, ctx):
        r = requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"],
                         json={"kinds": ["rg", "cnis", "rg", "INVALIDO", "laudo"], "nota": "  TEST_i356 nota  "}, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert [p["kind"] for p in j["pedidos"]] == ["rg", "cnis", "laudo"]
        assert j["nota"] == "TEST_i356 nota"
        assert all(p["enviado"] is False for p in j["pedidos"])
        n = list(db.notifications.find({"user_id": ctx["u_cons"], "title": "O escritório pediu documentos"}, {"_id": 0}))
        assert len(n) == 1 and "TEST_i356 Escritorio A" in n[0]["body"] and n[0].get("url") == "/(tabs)"

    def test_enviado_quando_ha_documento(self, ctx):
        did = f"doc_TEST_i356{uuid.uuid4().hex[:6]}"
        db.documents.insert_one({"doc_id": did, "user_id": ctx["u_cons"], "kind": "rg", "name": "TEST_i356 rg.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        ctx["docs"].append(did)
        j = requests.get(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], timeout=30).json()
        st = {p["kind"]: p["enviado"] for p in j["pedidos"]}
        assert st == {"rg": True, "cnis": False, "laudo": False}

    def test_salvar_vazio_sem_notificacao(self, ctx):
        r = requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], json={"kinds": ["xx"], "nota": ""}, timeout=30)
        assert r.status_code == 200 and r.json()["pedidos"] == []
        assert db.notifications.count_documents({"user_id": ctx["u_cons"], "title": "O escritório pediu documentos"}) == 1
        requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], json={"kinds": ["rg", "cnis", "laudo"], "nota": "TEST_i356 nota"}, timeout=30)

    def test_validacao_nota_longa_422(self, ctx):
        r = requests.put(f"{API}/office/clients/{ctx['cli']}/pedido-docs", headers=ctx["hA"], json={"kinds": ["rg"], "nota": "x" * 301}, timeout=30)
        assert r.status_code == 422


class TestClientePainel:
    def test_painel_pedidos_e_andamento(self, ctx):
        oid = ctx["oid"]
        now = datetime.now(timezone.utc)
        cid1, cid2 = f"case_TEST_i356a{uuid.uuid4().hex[:4]}", f"case_TEST_i356b{uuid.uuid4().hex[:4]}"
        db.office_cases.insert_many([{"office_id": oid, "case_id": cid1, "client_id": ctx["cli"], "title": "TEST_i356"},
                                     {"office_id": oid, "case_id": cid2, "client_id": "outro_cliente", "title": "TEST_i356 alheio"}])
        db.casos_trilhas.insert_many([
            {"chave": f"o:{oid}", "caso_id": cid1, "codigo": "diagnostico-caso", "etapa_atual": "meio", "concluido": False, "updated_at": now},
            {"chave": f"o:{oid}", "caso_id": cid1, "codigo": "relatorio-caso", "etapa_atual": "fim", "concluido": True, "updated_at": now - timedelta(hours=1)},
            {"chave": f"o:{oid}", "caso_id": cid2, "codigo": "relatorio-caso", "etapa_atual": "inicio", "concluido": False, "updated_at": now}])
        r = requests.get(f"{API}/app/cliente/painel", headers=ctx["h_cons"], timeout=30)
        assert r.status_code == 200, r.text
        rows = r.json()
        assert len(rows) == 1
        p = rows[0]
        assert p["escritorio"] == "TEST_i356 Escritorio A" and p["nota"] == "TEST_i356 nota"
        assert {x["kind"]: x["enviado"] for x in p["pedidos"]} == {"rg": True, "cnis": False, "laudo": False}
        assert len(p["andamento"]) == 2, p["andamento"]
        a0, a1 = p["andamento"]
        assert a0["servico"].startswith("Diagnóstico do") and a0["passo"] == 2 and "análise" in a0["etapa"].lower()
        assert a1["etapa"] == "Concluído" and a1["passo"] == 4
        assert set(a0.keys()) <= {"servico", "etapa", "passo", "atualizado"}  # sem detalhes internos
        assert "devolutivas" in p and isinstance(p["devolutivas"], list)
        assert "'_id'" not in str(rows)

    def test_outro_usuario_nao_ve(self, ctx):
        r = requests.get(f"{API}/app/cliente/painel", headers=ctx["h_outro"], timeout=30)
        assert r.status_code == 200 and r.json() == []
        r = requests.get(f"{API}/app/cliente/painel", headers=ctx["hA"], timeout=30)
        assert r.status_code == 200 and r.json() == []
