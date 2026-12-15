"""Iter288 - trava FISCAL-01 na rota nf_emitir, em processo, com a ACBr substituída por um alarme (nenhuma chamada real).
Uso: python tests/inproc_fiscal_trava_iter288.py  (requer /tmp/ui286.json)"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
import server as S  # noqa: E402
from fastapi import HTTPException  # noqa: E402

CTX = json.load(open("/tmp/ui286.json"))["contabil"]
OID, UID = CTX["oid"], CTX["uid"]
CNPJ = "11222333000181"
chamadas = []


async def alarme(*a, **k):
    chamadas.append(a)
    raise RuntimeError("ACBR CHAMADA - NAO DEVIA")


async def main():
    S._nf.chamar = alarme
    mes = S.datetime.now(S.TZ).strftime("%Y-%m")
    await S.db.subscriptions.insert_one({"office_id": OID, "user_id": UID, "ilimitado": True, "status": "ativa", "plano": "ilim_contador", "TEST_": True})
    await S.db.nfse_emitentes.insert_one({"office_id": OID, "cnpj": CNPJ, "certificado_ok": True, "removido_em": None, "proximo_numero": 1, "nome_razao_social": "TEST_ Emit"})
    await S.db.franquia_mes.update_one({"office_id": OID, "mes": mes}, {"$set": {"notas": 38}}, upsert=True)
    ctx = {"office_id": OID, "user_id": UID, "role": "proprietario", "office": {"kind": "contabil", "office_id": OID}}
    b = S.NfNotaIn(cnpj=CNPJ, tomador_doc="11144477735", tomador_nome="TEST_ Tomador", valor=10, descricao="TEST_ servico", codigo_servico="010101", confirmar=True)
    try:
        try:
            await S.nf_emitir(b, ctx)
            print("FAIL: emitiu sem trava")
        except HTTPException as e:
            print("status", e.status_code, e.detail)
            assert e.status_code == 402 and e.detail["codigo"] == "FISCAL-01", e.detail
        notas = await S.db.nfse_notas.count_documents({"office_id": OID})
        print("acbr_chamadas", len(chamadas), "nfse_notas", notas)
        assert not chamadas and notas == 0
        # autorizado: a trava libera (a ACBr é o alarme -> deve chegar nela)
        await S.db.franquia_mes.update_one({"office_id": OID, "mes": mes}, {"$set": {"excedente_autorizado.notas": True}})
        try:
            await S.nf_emitir(b, ctx)
        except Exception as e:  # noqa: BLE001
            print("autorizado ->", type(e).__name__, getattr(e, "detail", str(e))[:120] if isinstance(getattr(e, "detail", str(e)), str) else getattr(e, "detail", None))
        print("acbr_chamadas_apos_autorizar", len(chamadas))
        print("PASS" if len(chamadas) == 1 else "CHECK")
    finally:
        await S.db.subscriptions.delete_many({"office_id": OID, "TEST_": True})
        await S.db.nfse_emitentes.delete_many({"office_id": OID, "cnpj": CNPJ})
        await S.db.nfse_notas.delete_many({"office_id": OID})
        await S.db.nfse_log.delete_many({"office_id": OID})
        await S.db.franquia_mes.delete_many({"office_id": OID})


asyncio.run(main())
