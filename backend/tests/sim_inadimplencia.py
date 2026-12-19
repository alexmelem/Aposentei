"""Simulação do painel de inadimplência (dados só do escritório TESTSIM)."""
import asyncio, os, sys
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_inad"


async def main():
    db = S.db
    for c in ("gestao_lanc", "office_clients"):
        await db[c].delete_many({"office_id": OID})
    hoje = S.datetime.now(S.TZ).date()
    d = lambda n: (hoje + timedelta(days=n)).isoformat()  # noqa: E731
    await db.office_clients.insert_many([{"office_id": OID, "client_id": "c1", "name": "Ana Devedora", "whatsapp": "11999990000"},
                                         {"office_id": OID, "client_id": "c2", "name": "Beto Atrasado"}])
    base = {"office_id": OID, "tipo": "receber", "removido_em": None, "eid": "principal"}
    await db.gestao_lanc.insert_many([
        {**base, "lanc_id": "l1", "valor": 100, "vencimento": d(-40), "pago_em": None, "client_id": "c1", "cobranca": {"asaas_id": "x1"}},
        {**base, "lanc_id": "l2", "valor": 50, "vencimento": d(-2), "pago_em": None, "client_id": "c1"},
        {**base, "lanc_id": "l3", "valor": 300, "vencimento": d(-1), "pago_em": None, "client_id": "c2"},
        {**base, "lanc_id": "l4", "valor": 80, "vencimento": d(-5), "pago_em": d(-1), "client_id": "c2"},
        {**base, "lanc_id": "l5", "valor": 70, "vencimento": d(1), "pago_em": None, "client_id": None},
        {**base, "lanc_id": "l6", "valor": 999, "vencimento": d(-3), "pago_em": None, "client_id": "c1", "removido_em": S.now_utc()},
        {**base, "lanc_id": "l7", "valor": 999, "vencimento": d(-3), "pago_em": None, "client_id": "c1", "tipo": "pagar"}])
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "u", "office": {"office_id": OID, "kind": "escritorio"}}
    r = await S.gest_inadimplencia(ctx)
    print({k: v for k, v in r.items() if k != "clientes"})
    print([(c["nome"], c["total"], c["contas"], c["dias"]) for c in r["clientes"]])
    assert r["vencido_total"] == 450 and r["inadimplentes"] == 2
    assert r["clientes"][0]["nome"] == "Beto Atrasado" and r["clientes"][1]["dias"] == 40 and r["clientes"][1]["com_cobranca"] == 1
    try:
        await S.gest_inadimplencia({**ctx, "role": "apoio"})
        raise SystemExit("apoio passou")
    except S.HTTPException as e:
        assert e.status_code == 403
    for c in ("gestao_lanc", "office_clients"):
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
