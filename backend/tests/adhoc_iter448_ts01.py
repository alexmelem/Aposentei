# Iter448: _cobrar_leitura_ia em espaço de teste 30 dias sem créditos -> 402 TS-01 (planos True); plano pago sem crédito -> MO-07
import asyncio
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
import server  # noqa: E402
from fastapi import HTTPException  # noqa: E402


async def main():
    db = server.db
    res = {}
    for plano in ("teste30_escritorio", "ilim_escritorio_pro"):
        oid = f"of_TEST_i448{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        await db.subscriptions.insert_one({"office_id": oid, "status": "ativa", "ilimitado": True, "plano": plano, "teste_24h": plano.startswith("teste30"),
                                           "usos_extras": 0, "pago_ate": now + timedelta(days=29)})
        lim = server._cob.LIMITE_MES.get(plano, 0)
        for i in range(lim):
            await db.consumos.insert_one({"office_id": oid, "key": f"TEST_i448:{uuid.uuid4().hex}", "servico": "TEST", "creditos": 0, "status": "ilimitado", "custo_normal": 1, "at": now})
        try:
            await server._cobrar_leitura_ia({"office_id": oid}, "leitura-ia", [(uuid.uuid4().bytes, "application/pdf")])
            res[plano] = "SEM ERRO"
        except HTTPException as e:
            res[plano] = (e.status_code, e.detail)
        # teste30 com 1 extra: deve debitar extra e passar
        if plano.startswith("teste30"):
            await db.subscriptions.update_one({"office_id": oid}, {"$set": {"usos_extras": 1}})
            try:
                await server._cobrar_leitura_ia({"office_id": oid}, "leitura-ia", [(uuid.uuid4().bytes, "application/pdf")])
                s = await db.subscriptions.find_one({"office_id": oid})
                res["teste30_com_extra"] = f"ok usos_extras={s['usos_extras']}"
            except HTTPException as e:
                res["teste30_com_extra"] = (e.status_code, e.detail)
        await db.consumos.delete_many({"office_id": oid})
        await db.subscriptions.delete_one({"office_id": oid})
    for k, v in res.items():
        print(k, "=>", v)


asyncio.run(main())
