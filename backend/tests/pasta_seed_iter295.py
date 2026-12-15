# Seed/cleanup helper for Pasta do cliente tests (iteration 295). Usage: python pasta_seed_iter295.py seed <office_id> <cid> <user_id> | cleanup <cid...>
import asyncio
import json
import sys

sys.path.insert(0, "/app/backend")
import server  # noqa: E402


async def seed(office_id, cid, uid, email):
    if email:
        await server.db.office_clients.update_one({"office_id": office_id, "client_id": cid}, {"$set": {"email": email}})
    out = {}
    out["pdf"] = await server._pasta_guardar(office_id, cid, "TEST_NFSe_001", b"%PDF-1.4 TEST pdf content", "application/pdf", uid)
    out["xml"] = await server._pasta_guardar(office_id, cid, "TEST_NFSe_001", b"<?xml version='1.0'?><nfse>TEST</nfse>", "application/xml", uid)
    out["outro"] = await server._pasta_guardar(office_id, cid, "TEST_RG_cliente", b"\x89PNG TEST", "image/png", uid, kind="documento", origem="manual")
    print(json.dumps(out))


async def cleanup(cids):
    for cid in cids:
        await server.db.office_client_docs.delete_many({"client_id": cid})
        await server.db.pasta_links.delete_many({"client_id": cid})
        await server.db.office_clients.delete_one({"client_id": cid})
    print("cleaned", cids)


if __name__ == "__main__":
    if sys.argv[1] == "seed":
        asyncio.run(seed(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else ""))
    else:
        asyncio.run(cleanup(sys.argv[2:]))
