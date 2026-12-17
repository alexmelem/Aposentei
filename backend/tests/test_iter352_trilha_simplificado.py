# Iter352: relatório simplificado na trilha recurso-pericia-e-parecer (consumidor/contabil -> simplificado; advocacia -> RS-05)
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = "recurso-pericia-e-parecer"
CRIADOS = []


def _user(tag, perfil):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i352{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i352 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return {"uid": uid, "h": {"Authorization": f"Bearer {tok}"}, "oid": None, "cid": None}


def _office(u, kind):
    u["oid"] = requests.post(f"{API}/offices", headers=u["h"], json={"name": f"TEST_i352 {kind}", "kind": kind}, timeout=30).json()["office_id"]
    u["cid"] = requests.post(f"{API}/office/cases", headers=u["h"], json={"title": "TEST_i352 Caso"}, timeout=30).json()["case_id"]
    return u


@pytest.fixture(scope="module")
def contas():
    c = {"cons": _user("cons", "consumidor"), "outro": _user("outro", "consumidor"),
         "adv": _office(_user("adv", "escritorio"), "escritorio"), "cont": _office(_user("cont", "contabil"), "contabil")}
    yield c
    db.relatorios_simplificados.delete_many({"rel_id": {"$in": CRIADOS}})
    for v in c.values():
        db.relatorios_simplificados.delete_many({"user_id": v["uid"]})
        db.casos_trilhas.delete_many({"por": v["uid"]})
        if v["oid"]:
            for col in ("office_cases", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "subscriptions"):
                db[col].delete_many({"office_id": v["oid"]})
            db.offices.delete_one({"office_id": v["oid"], "name": {"$regex": "^TEST_i352"}})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i352"}})


def _url(caso):
    return f"{API}/casos/{caso}/servicos/{S}/relatorio-simplificado"


def test_sem_login_401():
    assert requests.get(_url("meu-caso"), timeout=30).status_code in (401, 403)
    assert requests.post(_url("meu-caso"), timeout=30).status_code in (401, 403)


def test_consumidor_get_vazio(contas):
    r = requests.get(_url("meu-caso"), headers=contas["cons"]["h"], timeout=30)
    assert r.status_code == 200, r.text[:300]
    d = r.json()
    assert d["simplificado"] is True and d["relatorios"] == []
    assert "relatório simplificado" in d["aviso"]


def test_advocacia_simplificado_false_e_409(contas):
    a = contas["adv"]
    r = requests.get(_url(a["cid"]), headers=a["h"], timeout=30)
    assert r.status_code == 200, r.text[:300]
    assert r.json() == {"simplificado": False, "relatorios": []}
    p = requests.post(_url(a["cid"]), headers=a["h"], timeout=30)
    assert p.status_code == 409, p.text[:300]
    assert p.json()["detail"]["codigo"] == "RS-05"


def test_contabil_caso_simplificado(contas):
    c = contas["cont"]
    r = requests.get(_url(c["cid"]), headers=c["h"], timeout=30)
    assert r.status_code == 200 and r.json()["simplificado"] is True


def test_caso_de_outro_404(contas):
    r = requests.get(_url(contas["adv"]["cid"]), headers=contas["outro"]["h"], timeout=30)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CS-01"
    assert requests.post(_url(contas["cont"]["cid"]), headers=contas["outro"]["h"], timeout=30).status_code == 404


def test_slug_invalido_422(contas):
    r = requests.get(f"{API}/casos/meu-caso/servicos/AB%20C!/relatorio-simplificado", headers=contas["cons"]["h"], timeout=30)
    assert r.status_code in (404, 422)


def test_consumidor_gera_duas_versoes(contas):
    h = contas["cons"]["h"]
    ids = []
    for _ in range(2):
        p = requests.post(_url("meu-caso"), headers=h, timeout=180)
        assert p.status_code == 200, p.text[:300]
        d = p.json()
        assert d["rel_id"].startswith("rs_") and len(d["texto"]) > 50 and d["slug"] == S
        assert "_id" not in d and "chave" not in d and "user_id" not in d and d["versao"] >= 1
        ids.append(d["rel_id"])
        CRIADOS.append(d["rel_id"])
    g = requests.get(_url("meu-caso"), headers=h, timeout=30).json()
    assert [x["rel_id"] for x in g["relatorios"]] == ids[::-1]
    assert [x["versao"] for x in g["relatorios"]] == [2, 1]
    assert all(x["created_at"] for x in g["relatorios"])
    # isolamento: outro consumidor não vê
    assert requests.get(_url("meu-caso"), headers=contas["outro"]["h"], timeout=30).json()["relatorios"] == []
