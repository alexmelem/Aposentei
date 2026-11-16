"""Teste manual: recibo PDF, lembrete de vencimento (3 dias) e confirmar/remarcar reunião pelo e-mail."""
import asyncio, os, uuid, httpx, subprocess, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL")][0] + "/api"


async def main():
    from server import _rsig
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    u = await db.users.find_one({"email": "teste@inssfacil.com"})
    uid = u["user_id"]
    await db.billings.delete_many({"user_id": uid, "test_marker": True})
    had_billing = await db.billings.find_one({"user_id": uid})
    pid_paid, pid_due = f"pay_t_{uuid.uuid4().hex[:6]}", f"pay_t_{uuid.uuid4().hex[:6]}"
    due = (datetime.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=3)).isoformat()
    aid = f"apt_rsvp_{uuid.uuid4().hex[:6]}"
    rows = [{"asaas_payment_id": pid_paid, "installment_number": 1, "value": 208.33, "status": "RECEIVED", "due_date": "2026-11-01", "description": "INSS Fácil — Plano de Apoio do App — parcela 1/12", "paid_at": datetime.now(timezone.utc)},
            {"asaas_payment_id": pid_due, "installment_number": 2, "value": 208.33, "status": "PENDING", "due_date": due, "bank_slip_url": "https://sandbox.asaas.com/b/pdf/x", "digitable_line": "123"}]
    if had_billing:
        await db.billings.update_one({"user_id": uid}, {"$push": {"payments": {"$each": rows}}})
    else:
        await db.billings.insert_one({"user_id": uid, "mode": "asaas", "payments": rows, "test_marker": True})
    await db.appointments.insert_one({"appointment_id": aid, "user_id": uid, "lawyer_name": "Dra. Teste", "scheduled_at": datetime.now(timezone.utc) + timedelta(days=2), "status": "confirmado", "created_at": datetime.now(timezone.utc)})
    try:
        async with httpx.AsyncClient(timeout=60) as c:
            t = (await c.post(f"{API}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"})).json()["session_token"]
            H = {"Authorization": f"Bearer {t}"}
            b = (await c.get(f"{API}/billing", headers=H)).json()
            paid = next(p for p in b["payments"] if p["asaas_payment_id"] == pid_paid)
            print("receipt_url:", bool(paid.get("receipt_url")), "open sem recibo:", "receipt_url" not in next(p for p in b["payments"] if p["asaas_payment_id"] == pid_due))
            r = await c.get(paid["receipt_url"])
            print("recibo", r.status_code, r.headers.get("content-type"), r.content[:4], len(r.content))
            print("recibo assinatura errada", (await c.get(f"{API}/billing/receipt/{pid_paid}?s=x")).status_code)
            print("recibo boleto em aberto", (await c.get(f"{API}/billing/receipt/{pid_due}?s={_rsig('rcpt', pid_due)}")).status_code)
            print("path advogado", (await c.post(f"{API}/path-choice", headers=H, json={"path": "advogado"})).status_code)
            ok = await c.get(f"{API}/appointments/{aid}/rsvp", params={"a": "confirm", "s": _rsig("rconfirm", aid)})
            print("rsvp confirm", ok.status_code, "Presença confirmada" in ok.text)
            print("rsvp sig errada", (await c.get(f"{API}/appointments/{aid}/rsvp", params={"a": "confirm", "s": "x"})).status_code)
            re_ = await c.get(f"{API}/appointments/{aid}/rsvp", params={"a": "reschedule", "s": _rsig("rreschedule", aid)})
            print("rsvp remarcar", re_.status_code, (await db.appointments.find_one({"appointment_id": aid}))["client_response"])
        subprocess.run(["sudo", "supervisorctl", "restart", "backend"], check=True)
        await asyncio.sleep(12)
        bb = await db.billings.find_one({"user_id": uid})
        print("lembrete vencimento marcado:", next(p for p in bb["payments"] if p["asaas_payment_id"] == pid_due).get("due_reminded"))
        print("aviso vencimento:", await db.notifications.count_documents({"user_id": uid, "title": "Seu boleto vence em 3 dias"}))
    finally:
        await db.billings.update_one({"user_id": uid}, {"$pull": {"payments": {"asaas_payment_id": {"$in": [pid_paid, pid_due]}}}})
        await db.billings.delete_many({"user_id": uid, "test_marker": True})
        await db.appointments.delete_one({"appointment_id": aid})
        await db.notifications.delete_many({"user_id": uid, "title": {"$in": ["Seu boleto vence em 3 dias", "Pedido de remarcação recebido"]}})


asyncio.run(main())
