# Iter391 in-process: lembrete de pagamento da Conta Digital (_baas_lembretes) — Pix, boleto, sem WhatsApp, escritório sem WA, falha de envio, sem reenvio.
# Nunca envia WhatsApp real: _wa_mandar/_wa_creds monkeypatched; a busca é restrita aos escritórios TEST deste script (não toca cobranças reais).
import asyncio
import sys
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, "/app/backend")
import server as S  # noqa: E402

env = []
TAG = uuid.uuid4().hex[:6]
OID, OID2 = f"of_TEST_lb_{TAG}", f"of_TEST_lb2_{TAG}"
FALHA = {"pay_TEST_F_" + TAG}


async def fake(oid, fone, txt, cid, origem):
    env.append({"oid": oid, "fone": fone, "txt": txt, "cid": cid, "origem": origem})
    return not any(f in txt for f in ["FALHAR"])


S._wa_mandar = fake
S._wa_creds = lambda o: bool((o or {}).get("wa"))
real_db = S.db


class Col:
    def __init__(self, c):
        self.c = c

    def __getattr__(self, k):
        return getattr(self.c, k)

    async def find_one_and_update(self, f, *a, **kw):
        return await self.c.find_one_and_update({**f, "office_id": {"$in": [OID, OID2]}}, *a, **kw)


class DB:
    def __getattr__(self, k):
        c = getattr(real_db, k)
        return Col(c) if k == "baas_transacoes" else c

    def __getitem__(self, k):
        return real_db[k]


async def main():
    S.db = DB()
    ok = True
    try:
        h = datetime.now(S.TZ).hour
        print("hora SP", h)
        if h < 9:
            print("SKIP: antes das 9h")
            return
        am = (datetime.now(S.TZ).date() + timedelta(days=1)).isoformat()
        d2 = (datetime.now(S.TZ).date() + timedelta(days=2)).isoformat()
        await real_db.offices.insert_many([{"office_id": OID, "name": "TEST Lemb", "kind": "escritorio", "created_at": S.now_utc(), "wa": {"x": 1}},
                                           {"office_id": OID2, "name": "TEST SemWA", "kind": "escritorio", "created_at": S.now_utc()}])
        await real_db.office_clients.insert_many([
            {"office_id": OID, "client_id": "oc_LB", "name": "Maria Souza", "whatsapp": "11988887777"},
            {"office_id": OID, "client_id": "oc_NOWA", "name": "Jose Sem"},
            {"office_id": OID, "client_id": "oc_FALHA", "name": "Ana Falha", "phone": "11977776666"},
            {"office_id": OID2, "client_id": "oc_X", "name": "Carlos", "whatsapp": "11966665555"}])
        base = {"office_id": OID, "tipo": "COBRANCA", "status": "PENDING", "vencimento": am, "valor": 150.0, "descricao": "Honorários", "lembrete_em": None, "em": S.now_utc()}
        docs = [
            {**base, "asaas_id": f"pay_TEST_PIX_{TAG}", "client_id": "oc_LB", "copia_cola": "0002PIXCOPIA", "link": "https://inv/pix"},
            {**base, "asaas_id": f"pay_TEST_BOL_{TAG}", "client_id": "oc_LB", "forma": "BOLETO", "linha": "23790.0000 LINHA", "pdf": "https://pdf/bol", "link": "https://inv/bol", "valor": 1234.5},
            {**base, "asaas_id": f"pay_TEST_NOWA_{TAG}", "client_id": "oc_NOWA", "copia_cola": "X"},
            {**base, "asaas_id": f"pay_TEST_F_{TAG}", "client_id": "oc_FALHA", "descricao": "FALHAR"},
            {**base, "asaas_id": f"pay_TEST_OF2_{TAG}", "office_id": OID2, "client_id": "oc_X", "copia_cola": "Y"},
            {**base, "asaas_id": f"pay_TEST_NOCLI_{TAG}", "client_id": None},
            {**base, "asaas_id": f"pay_TEST_PAGO_{TAG}", "client_id": "oc_LB", "status": "RECEIVED"},
            {**base, "asaas_id": f"pay_TEST_D2_{TAG}", "client_id": "oc_LB", "vencimento": d2},
            {**base, "asaas_id": f"pay_TEST_RISK_{TAG}", "client_id": "oc_LB", "status": "AWAITING_RISK_ANALYSIS", "link": "https://inv/risk"},
        ]
        await real_db.baas_transacoes.insert_many([dict(x) for x in docs])
        await S._baas_lembretes()
        await S._baas_lembretes()
        st = {x["asaas_id"].replace(f"_{TAG}", ""): x.get("lembrete_status") async for x in real_db.baas_transacoes.find({"office_id": {"$in": [OID, OID2]}})}
        print("status", st)
        print("enviados", len(env))
        exp = {"pay_TEST_PIX": "enviado", "pay_TEST_BOL": "enviado", "pay_TEST_NOWA": "sem_whatsapp", "pay_TEST_F": "falhou", "pay_TEST_OF2": "sem_whatsapp",
               "pay_TEST_NOCLI": None, "pay_TEST_PAGO": None, "pay_TEST_D2": None, "pay_TEST_RISK": "enviado"}
        for k, v in exp.items():
            r = "PASS" if st.get(k) == v else "FAIL"
            ok &= r == "PASS"
            print(r, k, "esperado", v, "obtido", st.get(k))
        n = len(env) == 4
        ok &= n
        print("PASS" if n else "FAIL", "4 envios (pix, boleto, falha, risk) sem reenvio na 2a execução:", len(env))
        pix = next((e for e in env if "0002PIXCOPIA" in e["txt"]), None)
        bol = next((e for e in env if "LINHA" in e["txt"]), None)
        for nome, cond in [("pix tem copia-cola + link + nome", pix and "Pix copia e cola" in pix["txt"] and "https://inv/pix" in pix["txt"] and "Maria" in pix["txt"]),
                           ("pix origem lembrete_pagamento e cid", pix and pix["origem"] == "lembrete_pagamento" and pix["cid"] == "oc_LB"),
                           ("boleto tem linha + pdf + link + valor", bol and "Linha digitável" in bol["txt"] and "https://pdf/bol" in bol["txt"] and "https://inv/bol" in bol["txt"] and "1.234,50" in bol["txt"]),
                           ("vencimento dd/mm", pix and f"{am[8:10]}/{am[5:7]}" in pix["txt"]),
                           ("fone normalizado", pix and pix["fone"].endswith("11988887777"))]:
            ok &= bool(cond)
            print("PASS" if cond else "FAIL", nome)
        if pix:
            print("--- msg pix:\n" + pix["txt"])
        if bol:
            print("--- msg boleto:\n" + bol["txt"])
    finally:
        for c in ["offices", "office_clients", "baas_transacoes"]:
            await real_db[c].delete_many({"office_id": {"$in": [OID, OID2]}})
        print("cleanup ok; RESULT", "ALL PASS" if ok else "SOME FAIL")


asyncio.run(main())
