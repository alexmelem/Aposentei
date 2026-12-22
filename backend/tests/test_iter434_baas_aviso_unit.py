# iter434 unit: textos do aviso da Conta Digital + webhook ACCOUNT_STATUS avisa os donos uma vez por evento (in-process, sem Asaas real)
import asyncio
import os
import sys
import uuid

import pytest

sys.path.insert(0, "/app/backend")
os.environ.setdefault("ASAAS_WEBHOOK_TOKEN", "TEST_tok_iter434")
import server  # noqa: E402


def test_aviso_aprovada():
    t, x = server._baas_aviso_conta("ACCOUNT_STATUS_GENERAL_APPROVAL_APPROVED")
    assert t == "Conta Digital aprovada" and "aprovou" in x


def test_aviso_documento_rejeitado():
    t, x = server._baas_aviso_conta("ACCOUNT_STATUS_DOCUMENT_REJECTED")
    assert "documento" in t.lower() and "os documentos" in x


def test_aviso_etapa_aprovada():
    t, x = server._baas_aviso_conta("ACCOUNT_STATUS_BANK_ACCOUNT_INFO_APPROVED")
    assert t == "Conta Digital: etapa aprovada" and "dados bancários" in x


def test_webhook_avisa_uma_vez(monkeypatch):
    import httpx
    tok = os.environ["ASAAS_WEBHOOK_TOKEN"]
    chamadas = []

    async def fake(oid, titulo, texto):
        chamadas.append((oid, titulo))

    monkeypatch.setattr(server, "_baas_avisar_donos", fake)
    acc = f"TEST_acc_{uuid.uuid4().hex[:8]}"
    oid = f"TEST_of_{uuid.uuid4().hex[:8]}"
    eid = f"TEST_evt_{uuid.uuid4().hex[:8]}"

    async def run():
        await server.db.baas_contas.insert_one({"office_id": oid, "asaas_id": acc, "status": "PENDING"})
        try:
            tr = httpx.ASGITransport(app=server.app)
            async with httpx.AsyncClient(transport=tr, base_url="http://t") as c:
                body = {"id": eid, "event": "ACCOUNT_STATUS_DOCUMENT_REJECTED", "accountStatus": {"id": acc}}
                r0 = await c.post("/api/baas/webhooks", json=body)
                r1 = await c.post("/api/baas/webhooks", json=body, headers={"asaas-access-token": tok})
                r2 = await c.post("/api/baas/webhooks", json=body, headers={"asaas-access-token": tok})
                b2 = {"id": eid + "b", "event": "ACCOUNT_STATUS_GENERAL_APPROVAL_APPROVED", "accountStatus": {"id": acc}}
                r3 = await c.post("/api/baas/webhooks", json=b2, headers={"asaas-access-token": tok})
            st = (await server.db.baas_contas.find_one({"asaas_id": acc}))["status"]
            return r0, r1, r2, r3, st
        finally:
            await server.db.baas_contas.delete_one({"asaas_id": acc, "office_id": oid})
            await server.db.baas_eventos.delete_many({"event_id": {"$in": [eid, eid + "b"]}})

    r0, r1, r2, r3, st = asyncio.get_event_loop().run_until_complete(run()) if False else asyncio.run(run())
    assert r0.status_code == 401
    assert r1.status_code == 200 and r1.json() == {"received": True}
    assert r2.json().get("duplicate") is True
    assert r3.status_code == 200 and st == "APPROVED"
    assert chamadas == [(oid, "Conta Digital: o Asaas pediu um documento"), (oid, "Conta Digital aprovada")]
