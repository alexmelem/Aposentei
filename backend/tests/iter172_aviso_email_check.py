"""Iter172: confere o conteúdo do e-mail do aviso de 80% (in-process, send_email substituído) e a deduplicação mensal. Dados TEST_ apagados por id."""
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import server  # noqa: E402
import iter169_seed as seed  # noqa: E402

enviados = []


async def fake_send(to, subject, html, **kw):
    enviados.append({"to": to, "subject": subject, "html": html})


async def main():
    server.send_email = fake_send
    server.PUBLIC_BASE["url"] = "https://exemplo.test"
    uid, _ = seed.criar_usuario("TEST_ Iter172 email")
    oid = f"of_test172_{uuid.uuid4().hex[:8]}"
    try:
        seed.db.users.update_one({"user_id": uid}, {"$set": {"email": "test_iter172_mail@exemplo.com"}})
        seed.db.offices.insert_one({"office_id": oid, "name": "TEST_ Iter172 Email <b>", "kind": "escritorio", "owner_user_id": uid, "created_at": server.now_utc()})
        seed.db.subscriptions.insert_one({"office_id": oid, "plano": "ilim_advogado", "ilimitado": True, "status": "ativa"})
        await server._aviso_uso_80(oid, 24, 30)
        await server._aviso_uso_80(oid, 25, 30)
        assert len(enviados) == 1, enviados
        m = enviados[0]
        print("SUBJECT:", m["subject"])
        print("HTML:", m["html"])
        assert m["to"] == "test_iter172_mail@exemplo.com"
        assert "24 de 30" in m["subject"] and "<b>24 de 30</b>" in m["html"]
        assert "+10 usos: R$ 93,40" in m["html"], "pacote +10 R$ 93,40 ausente"
        assert "https://exemplo.test/escritorio" in m["html"]
        assert "&lt;b&gt;" in m["html"], "nome do espaço não escapado"
        sub = seed.db.subscriptions.find_one({"office_id": oid})
        assert sub["aviso_uso"]["usados"] == 24 and sub["aviso_uso"]["limite"] == 30
        print("OK: e-mail do aviso 80% correto e deduplicado")
    finally:
        seed.db.offices.delete_one({"office_id": oid})
        seed.apagar(uid, [oid])


asyncio.run(main())
