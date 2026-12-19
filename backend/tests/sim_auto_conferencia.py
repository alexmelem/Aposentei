"""Simulação: envio da conferência ao contador, leitura da nota (XML) e nota automática na cobrança paga (dados só TESTSIM)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_na"
COLS = ("baas_transacoes", "office_clients", "conf_links", "cobranca_avisos")
XML = """<nfeProc><NFe><infNFe><ide><nNF>000123</nNF><dhEmi>2026-11-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>11222333000181</CNPJ><xNome>Papelaria Ltda</xNome></emit>
<total><ICMSTot><vNF>80.00</vNF></ICMSTot></total></infNFe></NFe></nfeProc>"""


async def main():
    db = S.db
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    # leitura XML
    r = S._nota_xml(XML)
    assert r == {"numero": "000123", "valor": 80.0, "emitente": "Papelaria Ltda", "cnpj": "11222333000181", "data": "2026-11-10"}, r
    # envio ao contador
    MAIL = []
    async def mail(**k): MAIL.append(k); return "id"
    S.send_email = mail
    off = {"office_id": OID, "name": "Escritório TESTSIM", "conf_contador": {"email": "delivered@resend.dev", "ativo": True}}
    assert await S._conf_enviar(off, "2026-11") and "/api/conferencia/doc/" in MAIL[-1]["html"] and "novembro/2026" in MAIL[-1]["subject"]
    tok = (await db.conf_links.find_one({"office_id": OID}))["token"]
    S.db.offices.find_one = (lambda q, p=None: asyncio.sleep(0, result=off)) if False else S.db.offices.find_one
    # nota automática: cobrança paga com cliente com CPF
    EMIT = []
    async def emitir(b, ctx): EMIT.append((b, ctx)); return {"nf_id": "nf_TSauto", "status": "processando"}
    S._nf_emitir = emitir
    S._baas_avisar_donos = lambda *a: asyncio.sleep(0)
    async def donos(oid): return ["u_dono"]
    S._baas_donos = donos
    async def cob(oid, l): return oid
    S._office_cobranca = cob
    of_real = S.db.offices
    class FakeOff:
        async def find_one(self, *a, **k): return {"office_id": OID, "name": "T", "kind": "escritorio", "nf_auto": {"ativo": True, "cnpj": "11222333000181", "codigo_servico": "171901", "aliquota": 2, "descricao": ""}}
    S.db = type("D", (), {"__getattr__": lambda self, n: FakeOff() if n == "offices" else getattr(db, n), "__getitem__": lambda self, n: db[n]})()
    try:
        await db.office_clients.insert_one({"office_id": OID, "client_id": "c1", "name": "Maria Silva", "cpf": "529.982.247-25"})
        t = {"office_id": OID, "tipo": "COBRANCA", "asaas_id": "pay_TSna", "client_id": "c1", "valor": 500.0, "contraparte": "Maria Silva", "descricao": "Honorários de consultoria", "status": "RECEIVED"}
        await db.baas_transacoes.insert_one(dict(t))
        await S._nf_automatica(t)
        await S._nf_automatica(t)  # segunda vez não emite de novo
        assert len(EMIT) == 1 and EMIT[0][0].tomador_doc == "52998224725" and EMIT[0][0].valor == 500.0 and EMIT[0][0].confirmar
        x = await db.baas_transacoes.find_one({"office_id": OID, "asaas_id": "pay_TSna"})
        assert x["nf_id"] == "nf_TSauto" and x["nf_auto"]["status"] == "emitida"
        # cliente sem CPF -> sem_documento
        await db.office_clients.insert_one({"office_id": OID, "client_id": "c2", "name": "Sem Doc"})
        t2 = {**t, "asaas_id": "pay_TSna2", "client_id": "c2"}
        await db.baas_transacoes.insert_one(dict(t2))
        await S._nf_automatica(t2)
        assert (await db.baas_transacoes.find_one({"office_id": OID, "asaas_id": "pay_TSna2"}))["nf_auto"]["status"] == "sem_documento" and len(EMIT) == 1
    finally:
        S.db = db
    print("leitura ok, envio ok, nota automatica ok", bool(tok), of_real is not None)
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
