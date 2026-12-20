# Iter422: Vitrine por Perfil (GET /api/planos/perfis, pública) e /office/members.kind usado pela tela /planos
import os, uuid, json, sys
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
S = {"users": [], "offices": []}


def mk_user(tag, perfil="escritorio"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i422{tag}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i422 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, tok, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def mk_office(h, name, kind):
    r = requests.post(f"{API}/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    S["offices"].append(oid)
    return oid


def clean():
    for o in S["offices"]:
        DB.office_members.delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i422": True})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


@pytest.fixture(scope="module")
def vit():
    r = requests.get(f"{API}/planos/perfis", timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _p(v, k):
    return next(x for x in v["perfis"] if x["perfil"] == k)


def _nomes(p):
    return [s["nome"] for s in p["servicos"]]


class TestVitrine:
    def test_public_no_auth_and_shape(self, vit):
        assert [x["perfil"] for x in vit["perfis"]] == ["escritorio", "contabil", "empresa"]
        assert vit["desconto_multiperfil"] == [10, 20]
        for p in vit["perfis"]:
            assert p["nome"].startswith("Aposentei! ")
            assert isinstance(p["para"], str) and p["para"]
            assert isinstance(p["a_partir_de"], (int, float)) and p["a_partir_de"] > 0
            assert isinstance(p["modulos"], list) and all(isinstance(m, str) for m in p["modulos"])
            assert isinstance(p["servicos"], list) and len(p["servicos"]) > 0
            for s in p["servicos"]:
                assert set(s) == {"nome", "compartilhado"}
                assert p["perfil"] not in s["compartilhado"]
                assert all(o in ("escritorio", "contabil", "empresa") for o in s["compartilhado"])
            assert isinstance(p["planos"], list) and len(p["planos"]) >= 1
            assert _nomes(p) == sorted(_nomes(p))
            assert len(set(_nomes(p))) == len(_nomes(p)), "duplicate service names"

    def test_names(self, vit):
        assert _p(vit, "escritorio")["nome"] == "Aposentei! Jurídico"
        assert _p(vit, "contabil")["nome"] == "Aposentei! Contador"
        assert _p(vit, "empresa")["nome"] == "Aposentei! Empresa"

    def test_juridico_sem_pdv(self, vit):
        j = _p(vit, "escritorio")
        assert not any("PDV" in m for m in j["modulos"]), j["modulos"]
        assert not any("PDV" in s for s in _nomes(j))

    def test_empresa_pdv_sem_peca_judicial(self, vit):
        e = _p(vit, "empresa")
        assert "PDV e caixa" in e["modulos"], e["modulos"]
        assert "Peça judicial previdenciária" not in _nomes(e)

    def test_contador_cnis(self, vit):
        assert "Leitura do CNIS" in _nomes(_p(vit, "contabil"))

    def test_compartilhado_symmetric(self, vit):
        idx = {p["perfil"]: set(_nomes(p)) for p in vit["perfis"]}
        for p in vit["perfis"]:
            for s in p["servicos"]:
                for o in s["compartilhado"]:
                    assert s["nome"] in idx[o], f"{s['nome']} says shared with {o} but missing there"
                for o in idx:
                    if o != p["perfil"] and s["nome"] in idx[o]:
                        assert o in s["compartilhado"], f"{s['nome']} in {o} but not flagged"

    def test_a_partir_de_matches_billing_anual(self, vit):
        for p in vit["perfis"]:
            assert p["a_partir_de"] <= min(x["mensal"] for x in p["planos"] if x.get("mensal")) if any(x.get("mensal") for x in p["planos"]) else True


class TestOfficeKind:
    def test_members_kind_escritorio(self):
        try:
            _, _, h = mk_user("own")
            oid = mk_office(h, "TEST_i422 Escritorio Vitrine", "escritorio")
            r = requests.get(f"{API}/office/members", headers={**h, "X-Office-Id": oid}, timeout=30)
            assert r.status_code == 200, r.text
            d = r.json()
            assert d["role"] == "proprietario"
            assert d["office"]["kind"] == "escritorio"
            b = requests.get(f"{API}/office/billing", headers={**h, "X-Office-Id": oid}, timeout=30)
            assert b.status_code == 200, b.text
        finally:
            clean()


if __name__ == "__main__":  # UI setup helper: python file.py setup|clean
    if sys.argv[1] == "setup":
        uid, tok, h = mk_user("ui")
        oid = mk_office(h, "TEST_i422 Escritorio UI", "escritorio")
        json.dump({"uid": uid, "tok": tok, "oid": oid}, open("/tmp/iter422.json", "w"))
        print(oid)
    else:
        d = json.load(open("/tmp/iter422.json"))
        S["users"].append(d["uid"]); S["offices"].append(d["oid"]); clean(); print("cleaned")
