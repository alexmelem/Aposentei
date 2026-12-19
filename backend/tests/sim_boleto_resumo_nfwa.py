"""Simulação: linha digitável conferida, resumo semanal e nota fiscal no WhatsApp (dados só TESTSIM)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_bw"
COLS = ("baas_transacoes", "nfse_notas", "nf_links", "forn_pagamentos", "cobranca_avisos", "gestao_lanc")


def linha_valida(fator: int, valor_cent: int) -> str:
    """Monta uma linha digitável válida (banco 341) para o teste."""
    livre = "1" * 25
    base = "3419" + f"{fator:04d}{valor_cent:010d}" + livre
    soma, peso = 0, 2
    for c in reversed(base):
        soma += int(c) * peso
        peso = 2 if peso == 9 else peso + 1
    dv = 11 - soma % 11
    dv = 1 if dv in (0, 10, 11) else dv
    def m10(x):
        t, p = 0, 2
        for c in reversed(x):
            v = int(c) * p
            t += v // 10 + v % 10
            p = 1 if p == 2 else 2
        return str((10 - t % 10) % 10)
    c1 = "3419" + livre[:5]; c2 = livre[5:15]; c3 = livre[15:25]
    return c1 + m10(c1) + c2 + m10(c2) + c3 + m10(c3) + str(dv) + f"{fator:04d}{valor_cent:010d}"


async def main():
    db = S.db
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    hoje = S.datetime.now(S.TZ).date()
    fator = 1000 + (hoje - S.date(2025, 2, 22)).days + 5
    l = linha_valida(fator, 12345)
    bi = S._boleto_info(l)
    assert bi == {"valida": True, "valor": 123.45, "vencimento": (hoje + S.timedelta(days=5)).isoformat()}, bi
    errada = l[:40] + ("0" if l[40] != "0" else "1") + l[41:]
    assert S._boleto_info(errada) == {"valida": False}
    print("boleto ok")
    # nota no WhatsApp: nota autorizada -> link público e envio depois do recibo
    S.PUBLIC_BASE["url"] = "https://exemplo.test"
    WA = []
    async def wa(oid, fone, texto, *a, **k): WA.append(texto); return True
    async def fone(t): return {"name": "Escritório"}, {"name": "Maria Silva"}, "5511988887777"
    async def donos(oid): return ["u_dono"]
    async def cob(oid, l): return oid
    S._wa_mandar, S._cob_cliente_fone, S._baas_donos, S._office_cobranca = wa, fone, donos, cob
    await db.nfse_notas.insert_one({"office_id": OID, "nf_id": "nf_TSbw", "referencia": "tsbw", "status": "autorizada", "numero": "77", "valor": 500.0})
    await db.baas_transacoes.insert_one({"office_id": OID, "tipo": "COBRANCA", "asaas_id": "pay_TSbw", "client_id": "c1", "valor": 500.0, "status": "RECEIVED",
                                         "pago_em": S.now_utc(), "recibo_status": "enviado", "nf_id": "nf_TSbw", "nf_auto": {"status": "emitida"}, "nf_whats": None})
    await S._nf_whatsapp_depois()
    assert WA and "https://exemplo.test/api/nfse/doc/" in WA[-1] and "nota fiscal" in WA[-1]
    x = await db.baas_transacoes.find_one({"asaas_id": "pay_TSbw"})
    assert x["nf_whats"]["status"] == "enviado"
    await S._nf_whatsapp_depois()
    assert len(WA) == 1  # não repete
    print("nota whatsapp ok")
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
