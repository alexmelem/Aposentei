# Iter88 cleanup: cancela no Asaas as cobranças de créditos criadas pelos clientes TEST deste run (nome "TEST Iter88*", e-mail test_iter88*)
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server


async def main():
    print("env:", server._asaas_env())
    custs = []
    for name in ("TEST Iter88", "TEST Iter88 UI"):
        r = await server._asaas("GET", "/customers", params={"name": name, "limit": 100})
        custs += [c for c in r.get("data", []) if (c.get("email") or "").startswith("test_iter88")]
    for c in {c["id"]: c for c in custs}.values():
        ps = await server._asaas("GET", "/payments", params={"customer": c["id"], "limit": 100})
        for p in ps.get("data", []):
            if p.get("status") == "PENDING" and "Conferência por IA" in (p.get("description") or ""):
                await server._asaas("DELETE", f"/payments/{p['id']}")
                print("deleted payment", p["id"], c["email"])
        await server._asaas("DELETE", f"/customers/{c['id']}")
        print("deleted customer", c["id"], c["email"])


asyncio.run(main())
