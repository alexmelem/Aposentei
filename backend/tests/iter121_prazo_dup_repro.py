"""Repro (iter121): data informada pelo titular + nova leitura da carta => _prazo_da_carta faz upsert e cria 2º documento em db.prazos."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402


async def main():
    uid = f"TEST_user_it121_{uuid.uuid4().hex[:6]}"
    try:
        await server.db.prazos.insert_one({"user_id": uid, "tipo": "recurso", "data_carta": "2026-11-15", "origem": "informado", "avisos": [], "atualizado_em": datetime.now(timezone.utc)})
        await server._prazo_da_carta(uid, {"concessao": {"resultado": "Indeferido", "data_carta": "2026-11-20"}})
        n = await server.db.prazos.count_documents({"user_id": uid, "tipo": "recurso"})
        print("docs_prazo_para_o_mesmo_usuario:", n)
    finally:
        await server.db.prazos.delete_many({"user_id": uid})


asyncio.run(main())
