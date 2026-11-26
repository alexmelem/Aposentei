# Iter87: _drive_save lock por cliente — serialização e limpeza do dict _DRIVE_LOCKS (Drive mockado, sem rede)
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: E402

active, peak, calls = {}, {}, []


async def fake_locked(user, filename, data, mime):
    uid = user["user_id"]
    active[uid] = active.get(uid, 0) + 1
    peak[uid] = max(peak.get(uid, 0), active[uid])
    calls.append(filename)
    await asyncio.sleep(0.05)
    active[uid] -= 1
    return {"folder_id": "f", "file_id": filename}


async def main():
    server._drive_save_locked = fake_locked
    u = {"user_id": "TEST_lock_u1"}
    # 1) 2 envios simultâneos
    await asyncio.gather(*[server._drive_save(u, f"a{i}", b"", "x") for i in range(2)])
    print("T1 two concurrent peak:", peak.get("TEST_lock_u1"), "dict size:", len(server._DRIVE_LOCKS))
    # 2) 3 simultâneos
    peak.clear()
    await asyncio.gather(*[server._drive_save(u, f"b{i}", b"", "x") for i in range(3)])
    print("T2 three concurrent peak:", peak.get("TEST_lock_u1"), "dict size:", len(server._DRIVE_LOCKS))
    # 3) chegadas escalonadas (novo envio chega enquanto outros ainda esperam o cadeado)
    peak.clear()

    async def later(i, delay):
        await asyncio.sleep(delay)
        return await server._drive_save(u, f"c{i}", b"", "x")
    await asyncio.gather(later(0, 0), later(1, 0.01), later(2, 0.01), later(3, 0.055), later(4, 0.06), later(5, 0.11))
    print("T3 staggered peak (deve ser 1):", peak.get("TEST_lock_u1"), "dict size:", len(server._DRIVE_LOCKS))
    # 4) muitos clientes diferentes -> dict volta a 0
    await asyncio.gather(*[server._drive_save({"user_id": f"TEST_lock_m{i}"}, "x", b"", "x") for i in range(200)])
    print("T4 200 clients dict size after:", len(server._DRIVE_LOCKS))
    # 5) exceção dentro do envio não deixa cadeado preso
    async def boom(*a):
        raise RuntimeError("x")
    server._drive_save_locked = boom
    try:
        await server._drive_save({"user_id": "TEST_lock_err"}, "x", b"", "x")
    except RuntimeError:
        pass
    print("T5 after exception dict size:", len(server._DRIVE_LOCKS))


asyncio.run(main())
