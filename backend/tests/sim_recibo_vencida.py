"""Simulação: recibo no WhatsApp ao confirmar o pagamento e reenvio 3 dias após o vencimento (Asaas e WhatsApp falsos)."""
import asyncio, os, sys
from datetime import datetime as _dt, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID, CID = "TESTSIM_rec", "oc_TESTSIM_rec"
ENVIOS = []
STATUS = {"pay_V1": "OVERDUE", "pay_V2": "RECEIVED"}


async def fake(method, path, key, body=None, params=None, base=None):
    pid = path.split("/")[2] if path.startswith("/payments/") else None
    if path.endswith("/pixQrCode"):
        return {"payload": "0002PIXNOVO", "encodedImage": "x"}
    if pid:
        return {"id": pid, "status": STATUS[pid], "invoiceUrl": "https://asaas/i/" + pid, "value": 100, "paymentDate": "2026-12-18"}
    raise AssertionError(path)


async def wa(oid, fone, texto, client_id=None, por=None):
    ENVIOS.append((por, texto))
    return True


class Dez(_dt):
    @classmethod
    def now(cls, tz=None):
        return _dt(2026, 12, 19, 10, 0, tzinfo=tz)


async def main():
    db = S.db
    S._baas, S._wa_mandar, S._wa_creds = fake, wa, lambda o: "ok"
    S._baas_key = lambda c: "k"
    cols = ("baas_contas", "baas_transacoes", "gestao_lanc", "office_clients")
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    await db.baas_contas.insert_one({"office_id": OID, "enc": b"x", "status": "APPROVED"})
    await db.office_clients.insert_one({"office_id": OID, "client_id": CID, "name": "Joana Cliente", "whatsapp": "11999998888"})
    base = {"office_id": OID, "tipo": "COBRANCA", "conta": "digital", "forma": "PIX", "valor": 100.0, "client_id": CID, "descricao": "Honorários", "em": S.now_utc(),
            "vencida_em": None, "lembrete_em": S.now_utc(), "link": "https://asaas/i"}
    await db.baas_transacoes.insert_many([
        {**base, "asaas_id": "pay_R1", "status": "PENDING", "vencimento": "2026-12-30"},
        {**base, "asaas_id": "pay_V1", "status": "OVERDUE", "vencimento": "2026-12-16"},
        {**base, "asaas_id": "pay_V2", "status": "PENDING", "vencimento": "2026-12-16"},
        {**base, "asaas_id": "pay_V3", "status": "PENDING", "vencimento": "2026-12-15"}])
    # pagamento confirmado -> recibo pendente; repetir o aviso não duplica
    for _ in range(2):
        await S._baas_evento_pagamento({"id": "pay_R1", "status": "RECEIVED", "netValue": 98, "transactionReceiptUrl": "https://asaas/r/1"}, "digital", OID)
    t = await db.baas_transacoes.find_one({"asaas_id": "pay_R1"})
    assert t["recibo_status"] == "pendente"
    S.datetime = Dez
    try:
        await S._cob_avisos_whatsapp()
        await S._cob_avisos_whatsapp()  # segunda volta não reenvia nada
    finally:
        S.datetime = _dt
    rec = [x for x in ENVIOS if x[0] == "recibo_pagamento"]
    ven = [x for x in ENVIOS if x[0] == "cobranca_vencida"]
    print("recibos", len(rec), "|", rec[0][1].replace("\n", " ")[:160])
    print("vencidas", len(ven), "|", ven[0][1].replace("\n", " ")[:200])
    assert len(rec) == 2 and sum("https://asaas/r/1" in x[1] for x in rec) == 1  # R1 uma vez; V2 (pago sem aviso) também ganha recibo
    assert len(ven) == 1 and "0002PIXNOVO" in ven[0][1] and "16/12" in ven[0][1]
    v2 = await db.baas_transacoes.find_one({"asaas_id": "pay_V2"})
    assert v2["vencida_status"] == "ja_resolvida" and v2["status"] == "RECEIVED" and v2.get("recibo_status") == "enviado"
    assert (await db.baas_transacoes.find_one({"asaas_id": "pay_V3"})).get("vencida_em") is None
    for c in cols:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
