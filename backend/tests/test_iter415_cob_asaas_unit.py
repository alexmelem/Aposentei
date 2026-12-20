# Iter415: unit test _cob_cliente_asaas (avisos do Asaas desligados só quando o app avisa pelo WhatsApp). Sem chamar o Asaas real.
import asyncio, sys
import pytest

sys.path.insert(0, '/app/backend')
import server  # noqa: E402


class FakeOffices:
    def __init__(self, doc):
        self.doc = doc

    async def find_one(self, q, proj=None):
        return self.doc


class FakeDB:
    def __init__(self, doc):
        self.offices = FakeOffices(doc)


def run(monkeypatch, office, fone, existente=None, zap=True):
    calls = []

    async def fake_baas(method, path, k, body=None, params=None, base=None):
        calls.append((method, path, body, params))
        if method == "GET":
            return {"data": [existente] if existente else []}
        if path == "/customers":
            return {"id": "cus_NEW"}
        return {"id": path.split("/")[-1]}

    monkeypatch.setattr(server, "db", FakeDB(office))
    monkeypatch.setattr(server, "_baas", fake_baas)
    monkeypatch.setattr(server._zap, "configurado", lambda: zap)
    cid = asyncio.run(server._cob_cliente_asaas("k", "oid", "TEST Nome", "12345678909", "a@b.com", fone))
    return cid, calls


WA = {"office_id": "oid", "wa": {"instance": "inst"}}
NOWA = {"office_id": "oid"}


def test_new_customer_wa_and_phone_disables(monkeypatch):
    cid, calls = run(monkeypatch, WA, "(11) 98888-7777")
    assert cid == "cus_NEW"
    body = calls[-1][2]
    assert body["notificationDisabled"] is True and body["mobilePhone"] == "11988887777"


def test_new_customer_wa_no_phone_keeps_asaas(monkeypatch):
    _, calls = run(monkeypatch, WA, "123")
    assert calls[-1][2]["notificationDisabled"] is False and "mobilePhone" not in calls[-1][2]


def test_new_customer_no_wa_keeps_asaas(monkeypatch):
    _, calls = run(monkeypatch, NOWA, "11988887777")
    assert calls[-1][2]["notificationDisabled"] is False


def test_zap_not_configured_keeps_asaas(monkeypatch):
    _, calls = run(monkeypatch, WA, "11988887777", zap=False)
    assert calls[-1][2]["notificationDisabled"] is False


def test_existing_customer_updated_when_different(monkeypatch):
    cid, calls = run(monkeypatch, WA, "+55 11 98888-7777", existente={"id": "cus_1", "notificationDisabled": False})
    assert cid == "cus_1"
    assert calls[-1][:2] == ("POST", "/customers/cus_1") and calls[-1][2]["notificationDisabled"] is True


def test_existing_customer_not_updated_when_equal(monkeypatch):
    cid, calls = run(monkeypatch, NOWA, "", existente={"id": "cus_2", "notificationDisabled": False})
    assert cid == "cus_2" and len(calls) == 1 and calls[0][0] == "GET"


def test_existing_customer_reenabled_when_wa_disconnected(monkeypatch):
    _, calls = run(monkeypatch, NOWA, "11988887777", existente={"id": "cus_3", "notificationDisabled": True})
    assert calls[-1][:2] == ("POST", "/customers/cus_3") and calls[-1][2]["notificationDisabled"] is False
