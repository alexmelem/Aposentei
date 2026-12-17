# Iter341: DJEN (captação de publicações do diário) só no perfil advogado — permissões por kind do espaço e papel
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
MSG = "A captação de publicações do diário é só do perfil advogado."

ROTAS = [
    ("GET", "/office/djen", None),
    ("POST", "/office/djen/oabs", {"numero": "123456", "uf": "SP"}),
    ("DELETE", "/office/djen/oabs/123456/SP", None),
    ("POST", "/office/djen/coletar", None),
    ("POST", "/office/djen/sincronizar", {"numero": "123456", "uf": "SP", "itens": []}),
    ("GET", "/office/djen/publicacoes", None),
    ("GET", "/office/djen/prazos", None),
    ("POST", "/office/djen/prazos/TEST_x/feito", {"feito": True}),
    ("POST", "/office/djen/prazo", {"publicacao_id": "TEST_x", "vence": "2026-12-30"}),
]


def _user(tag, made):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i341{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i341 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    made["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", {"Authorization": f"Bearer {tok}"}


def _office(h, kind, made):
    r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i341 {kind}", "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    made["offices"].append(r.json()["office_id"])
    return r.json()["office_id"]


def _convidado(h_dono, role, made):
    uid, em, h = _user(role, made)
    inv = requests.post(f"{API}/office/invites", headers=h_dono, json={"email": em, "role": role}, timeout=30)
    assert inv.status_code == 200, inv.text
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers=h, timeout=30)
    assert acc.status_code == 200, acc.text
    return h


@pytest.fixture(scope="module")
def perfis():
    made = {"users": [], "offices": []}
    _, _, h_dono = _user("dono", made)
    _office(h_dono, "escritorio", made)
    p = {"dono_escritorio": h_dono, "advogado": _convidado(h_dono, "advogado", made)}
    for role in ("apoio", "compliance"):  # um escritório por papel (plano básico = 2 assentos)
        _, _, h_d = _user(f"dono{role}", made)
        _office(h_d, "escritorio", made)
        p[role] = _convidado(h_d, role, made)
    _, _, h_c = _user("contab", made)
    _office(h_c, "contabil", made)
    p["dono_contabil"] = h_c
    p["contabil_no_contabil"] = _convidado(h_c, "contabil", made)
    _, _, h_e = _user("empresa", made)
    _office(h_e, "empresa", made)
    p["dono_empresa"] = h_e
    yield p
    for oid in made["offices"]:
        for c in ("office_members", "office_invites", "subscriptions", "djen_oabs", "djen_coletas", "acesso_espaco_log", "assento_presenca"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i341"}})
    for uid in made["users"]:
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_i341"}})


def _call(h, m, path, body):
    return requests.request(m, f"{API}{path}", headers=h, json=body, timeout=40)


@pytest.mark.parametrize("perfil", ["apoio", "compliance", "dono_contabil", "contabil_no_contabil", "dono_empresa"])
@pytest.mark.parametrize("m,path,body", ROTAS)
def test_djen_recusa_nao_advogado(perfis, perfil, m, path, body):
    r = _call(perfis[perfil], m, path, body)
    assert r.status_code == 403, f"{perfil} {m} {path} -> {r.status_code} {r.text[:150]}"
    assert MSG in r.text


def test_djen_advogado_convidado_200(perfis):
    r = _call(perfis["advogado"], "GET", "/office/djen", None)
    assert r.status_code == 200, r.text
    assert "oabs" in r.json() and "limite" in r.json()


def test_djen_dono_do_escritorio_200(perfis):
    # dono de escritório de advocacia (papel 'proprietario') deve continuar usando o DJEN
    r = _call(perfis["dono_escritorio"], "GET", "/office/djen", None)
    assert r.status_code == 200, f"dono escritorio -> {r.status_code} {r.text[:150]}"


# Iter342: dono do escritório (proprietario) com 200 nas rotas de leitura, inclusive /prazos
@pytest.mark.parametrize("path", ["/office/djen", "/office/djen/publicacoes", "/office/djen/prazos", "/office/djen/prazos?mes=2026-12"])
def test_djen_dono_leituras_200(perfis, path):
    r = _call(perfis["dono_escritorio"], "GET", path, None)
    assert r.status_code == 200, f"{path} -> {r.status_code} {r.text[:150]}"


def test_djen_prazos_advogado_200(perfis):
    r = _call(perfis["advogado"], "GET", "/office/djen/prazos", None)
    assert r.status_code == 200, r.text
