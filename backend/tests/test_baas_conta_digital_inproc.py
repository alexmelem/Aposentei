# Conta Digital (Asaas BaaS) - in-process tests with server._baas MOCKED (production Asaas key: never call Asaas for real)
import asyncio, sys, uuid, datetime
import pytest
sys.path.insert(0, '/app/backend')
import server as S
from fastapi import HTTPException

CALLS = []


async def fake(method, path, key, body=None, params=None):
    CALLS.append((method, path, body))
    if path == "/accounts": return {"id": "acc_TEST_x", "walletId": "wal-TEST-0000-1111-2222", "apiKey": "$aact_TESTSUBKEY_123456"}
    if path == "/myAccount/status": return {"general": "APPROVED"}
    if path == "/myAccount/documents": return {"data": []}
    if path == "/finance/balance": return {"balance": 1.0}
    if path == "/wallets": return {"data": [{"id": "master-wallet-TEST"}]}
    if path == "/customers" and method == "GET": return {"data": []}
    if path == "/customers": return {"id": "cus_TEST"}
    if path == "/payments": return {"id": f"pay_TEST_{uuid.uuid4().hex[:6]}", "status": "PENDING", "invoiceUrl": "https://inv", "bankSlipUrl": "https://pdf"}
    if path.endswith("/identificationField"): return {"identificationField": "123LINHA"}
    if path == "/transfers": return {"id": "tr_TEST_x", "status": "PENDING"}
    raise AssertionError(f"unexpected Asaas call {path}")


S._baas = fake
R = {}


def _code(fn):
    async def run():
        try:
            await fn()
            return ("ok", None)
        except HTTPException as e:
            return (e.status_code, (e.detail or {}).get("codigo") if isinstance(e.detail, dict) else e.detail)
        except Exception as e:  # noqa
            return ("EXC", f"{type(e).__name__}: {e}")
    return run()


def _abrir(**kw):
    base = dict(personType="PF", name="TEST Fulano", email="t@t.com", cpfCnpj="529.982.247-25", mobilePhone="(11) 98888-7777", incomeValue=5000,
                address="Rua A", addressNumber="1", province="Centro", postalCode="01001-000", birthDate="1980-01-01", aceite=True)
    base.update(kw)
    return S.BaasAbrirIn(**base)


class Req:
    headers = {"host": "x.test"}


async def scenario():
    oid = f"of_TEST_baas_{uuid.uuid4().hex[:6]}"
    ctx = {"office_id": oid, "role": "proprietario", "user_id": "u_TEST", "office": {"kind": "escritorio"}}
    try:
        R["pf_sem_nasc"] = await _code(lambda: S.baas_abrir(_abrir(birthDate=None), Req(), ctx))
        R["pj_sem_tipo"] = await _code(lambda: S.baas_abrir(_abrir(personType="PJ", cpfCnpj="11.222.333/0001-81", birthDate=None, companyType=None), Req(), ctx))
        R["cpf_invalido"] = await _code(lambda: S.baas_abrir(_abrir(cpfCnpj="111.111.111-12"), Req(), ctx))
        R["aceite_false"] = await _code(lambda: S.baas_abrir(_abrir(aceite=False), Req(), ctx))
        R["membro_abrir"] = await _code(lambda: S.baas_abrir(_abrir(), Req(), {**ctx, "role": "membro"}))
        R["no_asaas_calls_on_validation"] = len(CALLS)
        R["sem_conta_previa"] = await _code(lambda: S.baas_transf_previa(S.BaasTransfIn(tipo="PIX", valor=10, pixChave="52998224725", pixTipo="CPF"), ctx))
        # lock doc with enc None (account opening in progress / crashed) -> GET ?atualizar=true
        await S.db.baas_contas.insert_one({"office_id": oid, "status": "CRIANDO", "enc": None, "criado_em": S.now_utc()})
        R["ver_criando_atualizar"] = await _code(lambda: S.baas_ver(True, ctx))
        await S.db.baas_contas.delete_one({"office_id": oid})
        # open (mocked) -> PENDING account
        r = await S.baas_abrir(_abrir(), Req(), ctx)
        R["abrir_status"] = r["status"]
        await S.db.baas_contas.update_one({"office_id": oid}, {"$set": {"status": "PENDING"}})
        amanha = datetime.date.today() + datetime.timedelta(days=2)
        R["cobrar_pendente"] = await _code(lambda: S.baas_cobrar(S.BaasCobrancaIn(nome="TEST Pag", cpfCnpj="52998224725", forma="PIX", valor=10, vencimento=amanha), ctx))
        await S.db.baas_contas.update_one({"office_id": oid}, {"$set": {"status": "APPROVED"}})
        R["cobrar_passado"] = await _code(lambda: S.baas_cobrar(S.BaasCobrancaIn(nome="TEST Pag", cpfCnpj="52998224725", forma="PIX", valor=10, vencimento=datetime.date(2020, 1, 1)), ctx))
        bol = await S.baas_cobrar(S.BaasCobrancaIn(nome="TEST Pag", cpfCnpj="52998224725", forma="BOLETO", valor=10, vencimento=amanha), ctx)
        R["boleto"] = bol.get("boleto")
        R["split"] = [c for c in CALLS if c[1] == "/payments"][-1][2].get("split")
        R["ted_faltando"] = await _code(lambda: S.baas_transf_previa(S.BaasTransfIn(tipo="TED", valor=10, banco="001", agencia="1234"), ctx))
        R["pix_sem_chave"] = await _code(lambda: S.baas_transf_previa(S.BaasTransfIn(tipo="PIX", valor=10, pixChave="", pixTipo="CPF"), ctx))
        R["wallet_invalida"] = await _code(lambda: S.baas_transf_previa(S.BaasTransfIn(tipo="ASAAS_WALLET", valor=10, walletId="xx"), ctx))
        p = await S.baas_transf_previa(S.BaasTransfIn(tipo="PIX", valor=10, pixChave="52998224725", pixTipo="CPF"), ctx)
        await S.db.baas_previas.update_one({"codigo": p["codigo"]}, {"$set": {"expira": S.now_utc() - datetime.timedelta(minutes=1)}})
        R["previa_expirada"] = await _code(lambda: S.baas_transferir(S.BaasConfirmaIn(codigo=p["codigo"]), ctx))
        p2 = await S.baas_transf_previa(S.BaasTransfIn(tipo="PIX", valor=10, pixChave="52998224725", pixTipo="CPF"), ctx)
        R["previa_outro_user"] = await _code(lambda: S.baas_transferir(S.BaasConfirmaIn(codigo=p2["codigo"]), {**ctx, "user_id": "u_TEST_other"}))
        R["transf_calls"] = len([c for c in CALLS if c[1] == "/transfers"])
        R["apoio_ver"] = await _code(lambda: S.baas_ver(False, {**ctx, "role": "apoio"}))
    finally:
        for col in ["baas_contas", "baas_transacoes", "baas_previas"]:
            await S.db[col].delete_many({"office_id": oid})
        # only drop the fake cached wallet (never the whole doc: it holds the admin-set taxa_pct)
        await S.db.app_settings.update_one({"key": "baas", "wallet_mestre": "master-wallet-TEST"}, {"$unset": {"wallet_mestre": ""}})


@pytest.fixture(scope="module", autouse=True)
def run_scenario():
    asyncio.run(scenario())


def test_pf_without_birthdate_cd07(): assert R["pf_sem_nasc"] == (422, "CD-07")
def test_pj_without_company_type_cd08(): assert R["pj_sem_tipo"] == (422, "CD-08")
def test_invalid_cpf_cd06(): assert R["cpf_invalido"] == (422, "CD-06")
def test_aceite_false_cd04(): assert R["aceite_false"] == (422, "CD-04")
def test_member_cannot_open_cd03(): assert R["membro_abrir"] == (403, "CD-03")
def test_validation_makes_no_asaas_call(): assert R["no_asaas_calls_on_validation"] == 0
def test_preview_without_account_cd09(): assert R["sem_conta_previa"] == (404, "CD-09")
def test_ver_atualizar_while_opening_no_500(): assert R["ver_criando_atualizar"] == ("ok", None), R["ver_criando_atualizar"]
def test_charge_on_pending_account_cd11(): assert R["cobrar_pendente"] == (409, "CD-11")
def test_charge_past_due_cd12(): assert R["cobrar_passado"] == (422, "CD-12")
def test_boleto_line_and_pdf(): assert R["boleto"] == {"linha": "123LINHA", "pdf": "https://pdf"}
def test_split_2pct_master(): assert R["split"] == [{"walletId": "master-wallet-TEST", "percentualValue": 2.0}]
def test_ted_missing_fields_cd15(): assert R["ted_faltando"] == (422, "CD-15")
def test_pix_missing_key_cd13(): assert R["pix_sem_chave"] == (422, "CD-13")
def test_wallet_invalid_cd14(): assert R["wallet_invalida"] == (422, "CD-14")
def test_expired_preview_410(): assert R["previa_expirada"] == (410, "CD-16")
def test_preview_other_user_410(): assert R["previa_outro_user"] == (410, "CD-16")
def test_no_transfer_sent_on_rejections(): assert R["transf_calls"] == 0
def test_apoio_cannot_view(): assert R["apoio_ver"][0] == 403
