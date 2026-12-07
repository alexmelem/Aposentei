"""Iter170: renderiza o recibo da assinatura em processo (send_email substituído) para conferir plano, forma, período e total. Dados TEST_ apagados pelo id."""
import asyncio
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402
import server  # noqa: E402

UTC = timezone.utc
cap = []


async def fake_send(**kw):
    cap.append(kw)
    return "fake"


async def main():
    server.send_email = fake_send
    uid, oid, bo = f"user_t170_{uuid.uuid4().hex[:6]}", f"off_t170_{uuid.uuid4().hex[:6]}", f"bo_t170_{uuid.uuid4().hex[:6]}"
    now = datetime.now(UTC)
    try:
        seed.db.users.insert_one({"user_id": uid, "name": "TEST_ Recibo", "email": "test_recibo170@example.com"})
        seed.db.offices.insert_one({"office_id": oid, "name": "TEST_ Escritório Recibo", "owner_user_id": uid, "kind": "escritorio", "created_at": now})
        seed.db.subscriptions.insert_one({"office_id": oid, "plano": "ilim_escritorio", "periodicidade": "trimestral", "ilimitado": True, "status": "ativa",
                                          "pago_ate": now + timedelta(days=90), "adicionais_pago_ate": now + timedelta(days=30)})
        seed.db.billing_orders.insert_one({"order_id": bo, "office_id": oid, "status": "pago", "paid_at": now, "forma": "BOLETO", "total": 1500.0, "itens": [
            {"tipo": "plano", "codigo": "ilim_escritorio", "descricao": "Ilimitado Escritório (trimestral)", "valor": 1403.43, "ilimitado": True, "periodicidade": "trimestral", "meses": 3},
            {"tipo": "taxa", "codigo": "assento", "descricao": "Usuário adicional", "valor": 199.0},
            {"tipo": "desconto", "codigo": "troca_plano", "descricao": "Crédito do Ilimitado Advogado (15 dias restantes)", "valor": -102.43}]})
        await server._recibo_assinatura(bo)
        await server._recibo_assinatura(bo)
        print("emails enviados:", len(cap))
        if cap:
            import re
            print("to:", cap[0]["to"], "| subject:", cap[0]["subject"])
            print(re.sub(r"<[^>]+>", " | ", cap[0]["html"]).replace(" |  | ", " | ")[:1500])
        print("recibo_em:", seed.db.billing_orders.find_one({"order_id": bo})["recibo_em"])
    finally:
        seed.db.users.delete_one({"user_id": uid})
        seed.db.offices.delete_one({"office_id": oid})
        seed.db.subscriptions.delete_one({"office_id": oid})
        seed.db.billing_orders.delete_one({"order_id": bo})


asyncio.run(main())
