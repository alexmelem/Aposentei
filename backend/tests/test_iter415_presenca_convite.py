# Iter415: Painel de Presença (GET /folha/empresas/{eid}/ponto/presenca) e Convite por WhatsApp (POST /convites-whatsapp)
import os, uuid
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
TZ = ZoneInfo(os.environ.get('TZ_NAME') or 'America/Sao_Paulo')
S = {"users": [], "offices": [], "emps": [], "bats": [], "evs": []}


def mk_user(tag, perfil="empresa"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i415{tag}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i415 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def mk_office(h, name, kind="empresa"):
    r = requests.post(f"{API}/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    S["offices"].append(oid)
    if not DB.subscriptions.find_one({"office_id": oid}):
        DB.subscriptions.insert_one({"office_id": oid, "ilimitado": True, "status": "ativa", "TEST_i415": True})
    return oid


def mk_emp(oid, **extra):
    e = f"TEST_e415_{uuid.uuid4().hex[:6]}"
    DB.folha_empresas.insert_one({"office_id": oid, "empresa_id": e, "razao": "TEST_Empresa Presenca 415", "regime": "simples", **extra})
    S["emps"].append((oid, e))
    return e


def mk_func(oid, eid, nome, jornada=None, **extra):
    fid = f"TEST_f415_{uuid.uuid4().hex[:6]}"
    DB.folha_funcionarios.insert_one({"office_id": oid, "empresa_id": eid, "func_id": fid, "nome": nome, "cargo": "Aux", "admissao": "2024-01-01",
                                      "salario": 2000, "ativo": True, **({"jornada": jornada} if jornada else {}), **extra})
    return fid


def bat(oid, eid, fid, dia, h):
    bid = f"pb_TEST{uuid.uuid4().hex[:8]}"
    S["bats"].append(bid)
    DB.ponto_batidas.insert_one({"office_id": oid, "empresa_id": eid, "func_id": fid, "batida_id": bid, "data": dia, "hora": h,
                                 "em": datetime.fromisoformat(f"{dia}T{h}:00").replace(tzinfo=TZ), "nsr": 990000, "tipo": "x"})


NOW = datetime.now(TZ)
HOJE = NOW.date().isoformat()
WD = NOW.weekday()
TODOS = [0, 1, 2, 3, 4, 5, 6]
J_CEDO = {"tipo": "semanal", "dias": TODOS, "entrada": "00:01", "saida": "00:40", "intervalo": 0, "turnos": []}  # faltou (se agora > 00:16)
J_TARDE = {"tipo": "semanal", "dias": TODOS, "entrada": "23:50", "saida": "23:58", "intervalo": 0, "turnos": []}  # aguardando
J_INT = {"tipo": "semanal", "dias": TODOS, "entrada": "00:01", "saida": "23:00", "intervalo": 60, "turnos": []}
J_FOLGA = {"tipo": "semanal", "dias": [d for d in TODOS if d != WD], "entrada": "00:01", "saida": "00:40", "intervalo": 0, "turnos": []}


@pytest.fixture(scope="module")
def env():
    if NOW.hour == 0 and NOW.minute < 20 or NOW.hour == 23 and NOW.minute > 45:
        pytest.skip("janela perto da meia-noite: regras de hora instáveis")
    uid, em, h = mk_user("dono")
    oid = mk_office(h, "TEST_i415 Empresa")
    eid = mk_emp(oid)
    f = {}
    f["t1"] = mk_func(oid, eid, "TEST A Trabalhando1", J_INT)
    f["a2"] = mk_func(oid, eid, "TEST B Almoco2", J_INT)
    f["s2"] = mk_func(oid, eid, "TEST C Saiu2SemIntervalo", {**J_INT, "intervalo": 0})
    f["t3"] = mk_func(oid, eid, "TEST D Trabalhando3", J_INT)
    f["s4"] = mk_func(oid, eid, "TEST E Saiu4", J_INT)
    f["fal"] = mk_func(oid, eid, "TEST F Faltou", J_CEDO)
    f["agu"] = mk_func(oid, eid, "TEST G Aguardando", J_TARDE)
    f["fol"] = mk_func(oid, eid, "TEST H Folga", J_FOLGA)
    f["fer"] = mk_func(oid, eid, "TEST I Ferias", J_CEDO)
    f["abo"] = mk_func(oid, eid, "TEST J Abono", J_CEDO)
    f["portal"] = mk_func(oid, eid, "TEST K Portal", J_INT, portal_user_id="user_TEST_fake")
    f["dem"] = mk_func(oid, eid, "TEST L Demitido", J_CEDO, demissao="2025-01-01")
    f["fut"] = mk_func(oid, eid, "TEST M Futuro", J_CEDO, admissao=(NOW.date() + timedelta(days=5)).isoformat())
    hh = ["00:02", "00:05", "00:08", "00:11"]
    for k, n in (("t1", 1), ("a2", 2), ("s2", 2), ("t3", 3), ("s4", 4), ("portal", 1)):
        for x in hh[:n]:
            bat(oid, eid, f[k], HOJE, x)
    ev = f"TEST_ev415_{uuid.uuid4().hex[:6]}"
    S["evs"].append(ev)
    DB.folha_eventos.insert_one({"office_id": oid, "empresa_id": eid, "func_id": f["fer"], "evento_id": ev, "tipo": "ferias", "ref": HOJE, "valores": {"dias": 3}})
    DB.ponto_ajustes.insert_one({"office_id": oid, "empresa_id": eid, "func_id": f["abo"], "ajuste_id": f"TEST_aj415_{uuid.uuid4().hex[:6]}", "data": HOJE,
                                 "status": "aprovado", "hora": None, "motivo": "TEST atestado"})
    # empresa com feriado local hoje
    eid_fer = mk_emp(oid, ponto={"feriados_locais": [{"data": HOJE, "nome": "TEST Feriado"}], "tolerancia_min": 5})
    ff = mk_func(oid, eid_fer, "TEST N Feriado", J_CEDO)
    # apoio + outro escritório
    a_uid, a_em, ha = mk_user("apoio", "escritorio")
    inv = requests.post(f"{API}/office/invites", headers=h, json={"email": a_em, "role": "apoio"}, timeout=30)
    tok = inv.json().get("invite_token") if inv.status_code == 200 else None
    if tok:
        requests.post(f"{API}/convites/{tok}/aceitar", headers=ha, timeout=30)
    x_uid, _, hx = mk_user("outro")
    mk_office(hx, "TEST_i415 Outra")
    yield {"h": {**h, "X-Office-Id": oid}, "oid": oid, "eid": eid, "f": f, "eid_fer": eid_fer, "ff": ff, "ha": {**ha, "X-Office-Id": oid}, "hx": hx, "apoio_ok": bool(tok)}
    # cleanup só dos ids criados
    DB.ponto_batidas.delete_many({"batida_id": {"$in": S["bats"]}})
    DB.folha_eventos.delete_many({"evento_id": {"$in": S["evs"]}})
    for o, e in S["emps"]:
        DB.ponto_ajustes.delete_many({"office_id": o, "empresa_id": e})
        DB.folha_funcionarios.delete_many({"office_id": o, "empresa_id": e})
        DB.folha_empresas.delete_many({"office_id": o, "empresa_id": e})
    for o in S["offices"]:
        DB.office_members.delete_many({"office_id": o})
        DB.office_invites.delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


def _pres(env, eid=None, h=None):
    return requests.get(f"{API}/folha/empresas/{eid or env['eid']}/ponto/presenca", headers=h or env["h"], timeout=30)


# --- Painel de Presença
class TestPresenca:
    def test_shape_and_route_not_swallowed(self, env):
        r = _pres(env)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("agora", "tolerancia_min", "contagem", "funcionarios", "data"):
            assert k in d
        assert d["data"] == HOJE and d["tolerancia_min"] == 10 or isinstance(d["tolerancia_min"], int)
        assert set(d["contagem"]) == {"trabalhando", "almoco", "saiu", "sem_saida", "faltou", "aguardando", "folga", "feriado", "abonado"}
        row = d["funcionarios"][0]
        for k in ("func_id", "nome", "status", "batidas", "entrada", "saida", "portal"):
            assert k in row

    def test_status_rules(self, env):
        d = _pres(env).json()
        st = {x["func_id"]: x for x in d["funcionarios"]}
        f = env["f"]
        exp = {"t1": "trabalhando", "a2": "almoco", "s2": "saiu", "t3": "trabalhando", "s4": "saiu", "fal": "faltou",
               "agu": "aguardando", "fol": "folga", "fer": "abonado", "abo": "abonado", "portal": "trabalhando"}
        got = {k: st.get(f[k], {}).get("status") for k in exp}
        assert got == exp, got
        assert st[f["portal"]]["portal"] is True and st[f["t1"]]["portal"] is False
        assert st[f["a2"]]["batidas"] == ["00:02", "00:05"]

    def test_excludes_demitido_and_future_admissao(self, env):
        ids = {x["func_id"] for x in _pres(env).json()["funcionarios"]}
        assert env["f"]["dem"] not in ids and env["f"]["fut"] not in ids

    def test_contagem_matches(self, env):
        d = _pres(env).json()
        c = d["contagem"]
        assert c["trabalhando"] == 3 and c["almoco"] == 1 and c["saiu"] == 2 and c["faltou"] == 1 and c["aguardando"] == 1 and c["folga"] == 1 and c["abonado"] == 2

    def test_feriado_and_custom_tolerancia(self, env):
        d = _pres(env, env["eid_fer"]).json()
        assert d["tolerancia_min"] == 5 and d["feriado"] == "TEST Feriado"
        assert d["funcionarios"][0]["status"] == "feriado" and d["contagem"]["feriado"] == 1

    def test_apoio_blocked(self, env):
        if not env["apoio_ok"]:
            pytest.skip("convite apoio falhou")
        assert _pres(env, h=env["ha"]).status_code == 403

    def test_other_office_404(self, env):
        assert _pres(env, h=env["hx"]).status_code == 404

    def test_no_auth_401(self, env):
        assert requests.get(f"{API}/folha/empresas/{env['eid']}/ponto/presenca", timeout=30).status_code == 401


# --- Convite por WhatsApp
class TestConviteWhatsapp:
    def test_409_without_wa(self, env):
        r = requests.post(f"{API}/folha/empresas/{env['eid']}/convites-whatsapp", headers=env["h"], json={"func_ids": []}, timeout=30)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "FC-01"

    def test_counts_with_instance(self, env):
        # backend process has ZAP configured: with wa.instance the route proceeds; no employee has telefone => nothing is really sent
        DB.offices.update_one({"office_id": env["oid"]}, {"$set": {"wa.instance": "TEST_inst"}})
        try:
            r = requests.post(f"{API}/folha/empresas/{env['eid']}/convites-whatsapp", headers=env["h"], json={}, timeout=30)
            if r.status_code == 409:
                pytest.skip("ZAP não configurado no processo")
            assert r.status_code == 200, r.text
            d = r.json()
            assert d["enviados"] == 0 and d["falhou"] == [] and d["ja_no_app"] == 1
            assert "TEST K Portal" not in d["sem_telefone"] and "TEST L Demitido" not in d["sem_telefone"] and "TEST A Trabalhando1" in d["sem_telefone"]
            r2 = requests.post(f"{API}/folha/empresas/{env['eid']}/convites-whatsapp", headers=env["h"], json={"func_ids": [env["f"]["t1"], env["f"]["portal"]]}, timeout=30)
            assert r2.json() == {"enviados": 0, "sem_telefone": ["TEST A Trabalhando1"], "ja_no_app": 1, "ja_convidados": 0, "falhou": []}
        finally:
            DB.offices.update_one({"office_id": env["oid"]}, {"$unset": {"wa": ""}})

    def test_apoio_blocked_and_other_office(self, env):
        if env["apoio_ok"]:
            assert requests.post(f"{API}/folha/empresas/{env['eid']}/convites-whatsapp", headers=env["ha"], json={}, timeout=30).status_code == 403
        assert requests.post(f"{API}/folha/empresas/{env['eid']}/convites-whatsapp", headers=env["hx"], json={}, timeout=30).status_code == 404
