"""Iter 180: link de teste grátis de 24 h (equipe) e adicional de peça judicial (R$ 60) no Recorrente jurídico."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    from server import make_jwt
    S["esc"] = _office("escritorio")
    seed.db.subscriptions.delete_many({"office_id": S["esc"]["oid"]})
    adm = seed.db.users.find_one({"role": "admin"}, {"_id": 0, "user_id": 1})
    S["adm"] = {"Authorization": f"Bearer {make_jwt(adm['user_id'])}"}
    yield
    o = S["esc"]
    for col in ("subscriptions", "offices", "office_members", "credit_grants"):
        seed.db[col].delete_many({"office_id": o["oid"]})
    seed.db.teste_links.delete_many({"nome": "TEST_ convidado"})
    seed.db.users.delete_many({"user_id": o["uid"]})


def test_teste_24h():
    r = requests.post(f"{BASE}/admin/teste-links", json={"perfil": "escritorio", "nome": "TEST_ convidado"}, headers=S["adm"], timeout=30)
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert requests.get(f"{BASE}/teste/{tok}", timeout=30).json()["usado"] is False
    assert requests.post(f"{BASE}/teste/{tok}/ativar", headers=S["esc"]["h"], timeout=30).status_code == 200
    sub = seed.db.subscriptions.find_one({"office_id": S["esc"]["oid"]})
    assert sub["teste_24h"] and sub["ilimitado"] and sub["peca"]["ativa"]
    assert requests.post(f"{BASE}/teste/{tok}/ativar", headers=S["esc"]["h"], timeout=30).json()["detail"] == "link_usado"
    assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "escritorio"}, headers=S["esc"]["h"], timeout=30).status_code == 403


def test_peca_adicional():
    seed.db.subscriptions.update_one({"office_id": S["esc"]["oid"]}, {"$set": {"teste_24h": False, "peca": {"ativa": False}, "pago_ate": datetime.now(timezone.utc) + timedelta(days=20)}})
    r = requests.post(f"{BASE}/office/cases/xyz/pecas", json={"slug": "recurso-indeferimento"}, headers={**S["esc"]["h"], "X-Office-Id": S["esc"]["oid"]}, timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "peca_adicional", r.text
    b = requests.get(f"{BASE}/office/billing", headers={**S["esc"]["h"], "X-Office-Id": S["esc"]["oid"]}, timeout=30).json()
    assert b["catalogo"]["peca"] == 60.0
