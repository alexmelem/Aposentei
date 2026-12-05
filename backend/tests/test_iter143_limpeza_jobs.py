# Iter143: rotas de auth removidas, entrada CPF+PIN, geração de peça em segundo plano (cliente e escritório)
import os, random, time, uuid
from datetime import datetime, timezone
import pytest
import requests
from pymongo import MongoClient


def _env(path, key):
    for ln in open(path):
        if ln.startswith(key + "="):
            return ln.split("=", 1)[1].strip().strip('"')


BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL")).rstrip("/") + "/api"
DB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
CRIADOS = {"users": [], "pedidos": [], "docs": [], "cases": [], "consumos": [], "jobs_users": []}


def _cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) == 1:
            continue
        for k in (10, 11):
            s = sum(a * b for a, b in zip(n, range(k, 1, -1)))
            n.append(0 if s * 10 % 11 == 10 else s * 10 % 11)
        return "".join(map(str, n))


def _criar_usuario():
    DB.contas_cpf_ip.delete_many({"em": {"$lt": datetime.now(timezone.utc)}, "teste_iter143": {"$exists": False}}) if False else None
    cpf = _cpf()
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_Iter143 Usuario", "pin": "4321", "aceite": True}, timeout=30)
    if r.status_code == 429:
        pytest.skip("limite por IP de criar-conta")
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d.get("user", {}).get("user_id") or DB.users.find_one({"cpf": cpf})["user_id"]
    CRIADOS["users"].append(uid)
    tok = d.get("session_token") or d.get("token")
    return {"cpf": cpf, "uid": uid, "h": {"Authorization": f"Bearer {tok}"}, "raw": d}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}, r.json()["user"]["user_id"]


def _esperar(job_id, h, limite=240):
    t0, j = time.time(), None
    vistos = []
    while time.time() - t0 < limite:
        r = requests.get(f"{BASE}/pecas/job/{job_id}", headers=h, timeout=30)
        assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
        j = r.json()
        vistos.append(j["estado"])
        if j["estado"] != "gerando":
            break
        time.sleep(5)
    return j, vistos, time.time() - t0


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for uid in CRIADOS["users"]:
        DB.pecas.delete_many({"user_id": uid}); DB.peca_jobs.delete_many({"user_id": uid}); DB.documents.delete_many({"user_id": uid})
        DB.servico_pedidos.delete_many({"user_id": uid}); DB.user_sessions.delete_many({"user_id": uid}); DB.users.delete_one({"user_id": uid})
    for c in CRIADOS["cases"]:
        DB.pecas.delete_many({"case_id": c}); DB.peca_jobs.delete_many({"case_id": c}); DB.office_cases.delete_one({"case_id": c})
    for c in CRIADOS["consumos"]:
        DB.consumos.delete_one({"_test_iter143": c})


# Rotas antigas removidas
@pytest.mark.parametrize("path", ["/auth/signup", "/auth/codigo/solicitar", "/auth/session", "/auth/apple", "/auth/providers", "/auth/facebook/start", "/auth/signup-pro", "/auth/forgot", "/auth/reset"])
def test_rotas_removidas(path):
    r1 = requests.post(f"{BASE}{path}", json={}, timeout=30)
    r2 = requests.get(f"{BASE}{path}", timeout=30)
    assert r1.status_code in (404, 405, 410) and r2.status_code in (404, 405, 410), (r1.status_code, r2.status_code)


# Entrada CPF+PIN e equipe
def test_pin_criar_entrar_me():
    u = _criar_usuario()
    r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": u["cpf"], "pin": "4321"}, timeout=30)
    assert r.status_code == 200, r.text
    tok = r.json().get("session_token") or r.json().get("token")
    me = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    assert me.status_code == 200 and me.json()["user_id"] == u["uid"]
    bad = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": u["cpf"], "pin": "9999"}, timeout=30)
    assert bad.status_code == 401


def test_admin_login_me():
    h, _ = _login("equipe@inssfacil.com", "EquipeINSS2026")
    me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30)
    assert me.status_code == 200 and me.json()["role"] == "admin"


def test_cliente_teste_pin():
    r = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": "99856982901", "pin": "0482"}, timeout=30)
    assert r.status_code == 200, r.text


# Jobs do cliente
def test_job_nao_pago_vira_erro_402():
    u = _criar_usuario()
    t0 = time.time()
    r = requests.post(f"{BASE}/pecas/job", json={"slug": "recurso-negativa"}, headers=u["h"], timeout=30)
    assert r.status_code == 200 and time.time() - t0 < 5, r.text
    j, _, _ = _esperar(r.json()["job_id"], u["h"], 30)
    assert j["estado"] == "erro" and j["status"] == 402 and j["detail"] == "servico_nao_pago", j


def test_job_cliente_pago_pronto_409_e_404():
    u = _criar_usuario()
    agora = datetime.now(timezone.utc)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_sp_{uuid.uuid4().hex[:8]}", "user_id": u["uid"], "slug": "recurso-negativa", "status": "pago", "created_at": agora})
    for k in ("cnis", "carta_inss"):
        DB.documents.insert_one({"doc_id": f"TEST_doc_{uuid.uuid4().hex[:8]}", "user_id": u["uid"], "kind": k, "filename": f"TEST_{k}.pdf",
                                 "deleted_at": None, "created_at": agora})
    t0 = time.time()
    r = requests.post(f"{BASE}/pecas/job", json={"slug": "recurso-negativa", "relato": "TEST_ benefício negado por falta de tempo de contribuição"},
                      headers=u["h"], timeout=30)
    dt = time.time() - t0
    assert r.status_code == 200 and dt < 5, (r.status_code, dt, r.text)
    jid = r.json()["job_id"]
    assert r.json()["estado"] == "gerando"
    # segundo job enquanto o primeiro gera
    r2 = requests.post(f"{BASE}/pecas/job", json={"slug": "recurso-negativa"}, headers=u["h"], timeout=30)
    assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "PJ-01", r2.text
    # job de outro usuário
    outro = _criar_usuario()
    r3 = requests.get(f"{BASE}/pecas/job/{jid}", headers=outro["h"], timeout=30)
    assert r3.status_code == 404
    j, vistos, gasto = _esperar(jid, u["h"])
    print(f"job cliente: {vistos[:3]}..{vistos[-1]} em {gasto:.0f}s -> {j}")
    assert j["estado"] == "pronto" and j.get("peca_id"), j
    p = requests.get(f"{BASE}/pecas", headers=u["h"], timeout=30)
    assert p.status_code == 200 and any(x["peca_id"] == j["peca_id"] for x in p.json()), p.text[:200]


# Jobs do escritório
def test_job_escritorio():
    h, _ = _login("test_owner_desat@exemplo.com", "Teste123!")
    me = requests.get(f"{BASE}/office/me", headers=h, timeout=30)
    oid = (me.json().get("office") or {}).get("office_id") or me.json().get("office_id") if me.status_code == 200 else None
    c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_Iter143 caso"}, headers=h, timeout=30)
    if c.status_code != 200:
        pytest.skip(f"sem escritório: {c.status_code} {c.text[:150]}")
    cid = c.json()["case_id"]
    CRIADOS["cases"].append(cid)
    if not oid:
        oid = DB.office_cases.find_one({"case_id": cid})["office_id"]
    tag = uuid.uuid4().hex[:8]
    DB.consumos.insert_one({"office_id": oid, "servico": "recurso-negativa", "status": "debitado", "at": datetime.now(timezone.utc), "_test_iter143": tag})
    CRIADOS["consumos"].append(tag)
    body = {"slug": "recurso-negativa", "relato": "TEST_ Segurado teve aposentadoria por idade negada, com 15 anos de contribuição no CNIS e 65 anos de idade."}
    t0 = time.time()
    r = requests.post(f"{BASE}/office/cases/{cid}/pecas/job", json=body, headers=h, timeout=30)
    assert r.status_code == 200 and time.time() - t0 < 5, r.text
    r2 = requests.post(f"{BASE}/office/cases/{cid}/pecas/job", json=body, headers=h, timeout=30)
    assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "PJ-01", r2.text
    j, vistos, gasto = _esperar(r.json()["job_id"], h)
    print(f"job escritório: {vistos[-1]} em {gasto:.0f}s -> {j}")
    assert j["estado"] == "pronto" and j.get("peca_id"), j


# Perfil primeiro: conta nova sem perfil; POST /me/perfil-inicial grava; catálogo por perfil
def test_perfil_inicial_e_catalogo():
    u = _criar_usuario()
    me = requests.get(f"{BASE}/auth/me", headers=u["h"], timeout=30).json()
    assert not me.get("perfil_inicial"), me.get("perfil_inicial")
    bad = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "hacker"}, headers=u["h"], timeout=30)
    assert bad.status_code == 422
    r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=u["h"], timeout=30)
    assert r.status_code == 200 and r.json()["perfil"] == "escritorio"
    me = requests.get(f"{BASE}/auth/me", headers=u["h"], timeout=30).json()
    assert me["perfil_inicial"] == "escritorio"
    for perf in ("consumidor", "escritorio", "contabil", "empresa"):
        c = requests.get(f"{BASE}/catalogo", params={"perfil": perf}, timeout=30)
        assert c.status_code == 200 and c.json()["itens"], (perf, c.text[:200])
    assert requests.get(f"{BASE}/catalogo", params={"perfil": "xyz"}, timeout=30).status_code == 404


def test_logout_invalida_sessao():
    u = _criar_usuario()
    r = requests.post(f"{BASE}/auth/logout", headers=u["h"], timeout=30)
    assert r.status_code == 200
    assert requests.get(f"{BASE}/auth/me", headers=u["h"], timeout=30).status_code == 401
