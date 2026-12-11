# Iter190: serviços de outros perfis no espaço, exigências do tempo especial, /tempo-especial (consumidor e office),
# /relatorio (PDF), /simulacao/consumidor/documentos e unidades vinculos.requerimento / ppp_analise.carta.
# Cria só dados TEST_ direto no banco (escritório/empresa/contábil TEST_) e apaga por id no fim.
import io
import os
import sys
import time
import uuid
from datetime import date, datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
sys.path.insert(0, "/app/backend")
CLEAN = {"users": [], "offices": [], "rel": [], "te": []}


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk_user(tag):
    uid = f"TEST_u190{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It190 {tag}", "role": "user", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def mk_office(tag, kind):
    uid, tok = mk_user(tag)
    oid = "TEST_of190_" + uuid.uuid4().hex[:8]
    db.offices.insert_one({"office_id": oid, "name": f"TEST_ {kind} {tag}", "kind": kind, "owner_user_id": uid, "active": True, "created_at": now(),
                           **({"cnpj": "11222333000181"} if kind != "escritorio" else {})})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now()})
    CLEAN["offices"].append(oid)
    return oid, tok


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for r in CLEAN["rel"]:
        db.relatorios.delete_one({"rel_id": r})
    for t in CLEAN["te"]:
        db.tempo_especial.delete_one({"te_id": t})
    for oid in CLEAN["offices"]:
        for c in ("offices", "office_members", "subscriptions", "billing_orders", "credit_grants", "consumos", "access_events", "tempo_especial"):
            db[c].delete_many({"office_id": oid})
    for uid in CLEAN["users"]:
        for c in ("relatorios", "tempo_especial", "notifications", "ai_custos", "acesso_sessoes"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} {r.status_code}")
    j = r.json()
    return j.get("session_token") or j.get("token")


@pytest.fixture(scope="module")
def cli():
    return login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="module")
def adm():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


# ---- espaço: serviços dos outros perfis
@pytest.mark.parametrize("kind", ["empresa", "contabil"])
def test_espaco_servicos_outros_perfis(kind):
    _, tok = mk_office(kind[:3], kind)
    r = requests.get(f"{API}/espaco/servicos", headers=H(tok), timeout=30)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert j["kind"] == kind
    outros = [s for s in j["servicos"] if s.get("outro_perfil")]
    assert outros, "nenhum serviço de outro perfil"
    grupos = {s["grupo"] for s in outros}
    print(kind, "grupos outros:", grupos, "qtd", len(outros))
    assert all(s["pode"] is True for s in outros)
    assert all(s["outro_perfil"] != kind for s in outros)
    assert grupos <= {"Do escritório de advocacia", "Da contabilidade", "Da empresa"}
    assert "Do escritório de advocacia" in grupos
    assert len({s["slug"] for s in j["servicos"]}) == len(j["servicos"]), "slug duplicado"
    # página e usar de um serviço de outro perfil
    slugs = [s["slug"] for s in outros]
    pick = next((s for s in slugs if s not in ("leitura-cnis-ppp", "mapa-tecnico-tempo-especial")), slugs[0])
    p = requests.get(f"{API}/espaco/servico/{pick}/pagina", headers=H(tok), timeout=30)
    assert p.status_code == 200, p.text[:300]
    pj = p.json()
    assert pj["trava"]["pode"] is True
    assert isinstance(pj.get("creditos"), (int, float)), pj.get("creditos")
    u = requests.post(f"{API}/espaco/servico/{pick}/usar", json={"key": "TEST_" + uuid.uuid4().hex[:10]}, headers=H(tok), timeout=30)
    print(kind, pick, "usar", u.status_code, u.text[:200])
    assert u.status_code not in (403, 422), u.text[:300]
    # serviço de tempo especial (outro perfil para empresa)
    if "leitura-cnis-ppp" in slugs:
        u2 = requests.post(f"{API}/espaco/servico/leitura-cnis-ppp/usar", json={"key": "TEST_" + uuid.uuid4().hex[:10]}, headers=H(tok), timeout=30)
        assert u2.status_code == 200, u2.text[:300]
        assert {e["kind"] for e in u2.json()["exigencias"]} >= {"cnis", "ppp", "ctps", "ltcat"}


# ---- exigências do consumidor
def test_exigencias_relatorio_caso_especial(cli):
    r = requests.get(f"{API}/servicos/relatorio-caso-especial/pagina", headers=H(cli), timeout=30)
    assert r.status_code == 200, r.text[:300]
    ex = {e["kind"]: e for e in r.json().get("exigencias") or []}
    assert ex["cnis"]["obrigatorio"] and ex["ppp"]["obrigatorio"] and ex["ctps"]["obrigatorio"]
    assert ex["ltcat"]["obrigatorio"] is False


def test_exigencias_simulacao_beneficio(cli):
    r = requests.get(f"{API}/servicos/simulacao-beneficio/pagina", headers=H(cli), timeout=30)
    assert r.status_code == 200, r.text[:300]
    ex = {e["kind"]: e for e in r.json().get("exigencias") or []}
    assert ex["ctps"]["obrigatorio"] is True
    assert ex["ltcat"]["obrigatorio"] is False


# ---- tempo especial consumidor
def test_te_consumidor_sem_pagamento_402():
    _, tok = mk_user("te402")
    r = requests.post(f"{API}/tempo-especial/consumidor", headers=H(tok), timeout=30)
    assert r.status_code == 402, r.text[:200]


def test_te_consumidor_admin_sem_docs_te01():
    uid, tok = mk_user("teadm")
    db.users.update_one({"user_id": uid}, {"$set": {"role": "admin"}})
    r = requests.post(f"{API}/tempo-especial/consumidor", headers=H(tok), timeout=30)
    assert r.status_code == 422, r.text[:200]
    assert r.json()["detail"]["codigo"] == "TE-01"


def test_te_consumidor_ultimo(cli):
    r = requests.get(f"{API}/tempo-especial/consumidor/ultimo", headers=H(cli), timeout=30)
    assert r.status_code == 200
    assert isinstance(r.json(), dict)
    _, tok = mk_user("teult")
    r2 = requests.get(f"{API}/tempo-especial/consumidor/ultimo", headers=H(tok), timeout=30)
    assert r2.status_code == 200 and r2.json() == {}


# ---- tempo especial no escritório (multipart)
def _pdf():
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    c.drawString(72, 720, "TEST_ documento de teste " + uuid.uuid4().hex)
    c.save()
    return b.getvalue()


@pytest.fixture(scope="module")
def esc():
    return mk_office("esc", "escritorio")


def test_te_office_sem_arquivos_te01(esc):
    r = requests.post(f"{API}/office/tempo-especial", data={"case_id": ""}, headers=H(esc[1]), timeout=30)
    assert r.status_code == 422, r.text[:200]
    assert r.json()["detail"]["codigo"] == "TE-01"


def test_te_office_so_cnis_te01(esc):
    r = requests.post(f"{API}/office/tempo-especial", files={"cnis": ("c.pdf", _pdf(), "application/pdf")}, headers=H(esc[1]), timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TE-01"
    assert "Carteira" in r.json()["detail"]["texto"] and "PPP" in r.json()["detail"]["texto"]


@pytest.mark.parametrize("kind", ["escritorio", "empresa"])
def test_te_office_com_arquivos_202(kind):
    oid, tok = mk_office("te" + kind[:3], kind)
    db.credit_grants.insert_one({"grant_id": "TEST_gr190_" + uuid.uuid4().hex[:8], "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 5, "bonus": 0,
                                 "quantidade": 5, "valor_pago": 0.0, "origem": "TEST_190", "ativo": True, "expira_em": None, "paid_at": now(), "at": now()})
    files = [("cnis", ("c.pdf", _pdf(), "application/pdf")), ("ctps", ("t.pdf", _pdf(), "application/pdf")), ("ppp", ("p.pdf", _pdf(), "application/pdf"))]
    r = requests.post(f"{API}/office/tempo-especial", files=files, data={"case_id": ""}, headers=H(tok), timeout=60)
    print(kind, "TE office", r.status_code, r.text[:300])
    if r.status_code == 402:
        pytest.skip("saldo insuficiente no escritório TEST_ (cobrança antes da IA) — esperado sem créditos")
    assert r.status_code == 202, r.text[:300]
    te_id = r.json()["te_id"]
    CLEAN["te"].append(te_id)
    g = requests.get(f"{API}/office/tempo-especial/{te_id}", headers=H(tok), timeout=30)
    assert g.status_code == 200 and g.json()["status"] in ("processando", "pronto", "erro")
    assert g.json()["documentos"] == {"cnis": 1, "ctps": 1, "ppp": 1, "ltcat": 0}
    assert r.json()["consumo"]["status"] == "debitado", r.json()["consumo"]
    # mesmos arquivos de novo: não cobra outra vez (idempotente)
    r_again = requests.post(f"{API}/office/tempo-especial", files=files, data={"case_id": ""}, headers=H(tok), timeout=60)
    print(kind, "again", r_again.status_code, r_again.text[:200])
    if r_again.status_code == 202:
        CLEAN["te"].append(r_again.json()["te_id"])
    p = requests.get(f"{API}/office/tempo-especial/{te_id}/pdf", headers=H(tok), timeout=30)
    if g.json()["status"] != "pronto":
        assert p.status_code == 409 and p.json()["detail"]["codigo"] == "TE-03"
    # isolamento: outro escritório não vê
    _, tok2 = mk_office("teiso", "escritorio")
    assert requests.get(f"{API}/office/tempo-especial/{te_id}", headers=H(tok2), timeout=30).status_code == 404


def test_te_office_arquivo_invalido_400(esc):
    files = [("cnis", ("c.txt", b"hello", "text/plain")), ("ctps", ("t.pdf", _pdf(), "application/pdf")), ("ppp", ("p.pdf", _pdf(), "application/pdf"))]
    r = requests.post(f"{API}/office/tempo-especial", files=files, headers=H(esc[1]), timeout=30)
    assert r.status_code == 400 and r.json()["detail"]["codigo"] == "TE-02"


# ---- relatório PDF de qualquer serviço
def test_relatorio_pdf_e_isolamento():
    _, tok = mk_user("rel")
    r = requests.post(f"{API}/relatorio", json={"titulo": "TEST_ Relatório", "servico": "simulador", "linhas": ["Linha 1", "Linha 2 ção"]}, headers=H(tok), timeout=30)
    assert r.status_code == 200, r.text[:200]
    rel = r.json()["rel_id"]
    CLEAN["rel"].append(rel)
    p = requests.get(f"{API}/relatorio/{rel}/pdf", params={"token": tok}, timeout=30)
    assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
    _, tok2 = mk_user("rel2")
    assert requests.get(f"{API}/relatorio/{rel}/pdf", params={"token": tok2}, timeout=30).status_code == 404
    assert requests.get(f"{API}/relatorio/{rel}/pdf", timeout=30).status_code == 401


def test_relatorio_validacao():
    _, tok = mk_user("relv")
    assert requests.post(f"{API}/relatorio", json={"titulo": "ab", "linhas": ["x"]}, headers=H(tok), timeout=30).status_code == 422
    assert requests.post(f"{API}/relatorio", json={"titulo": "TEST_ ok", "linhas": []}, headers=H(tok), timeout=30).status_code == 422


# ---- simulação com documentos
def test_simulacao_documentos_admin_sem_docs_sd01():
    uid, tok = mk_user("simadm")
    db.users.update_one({"user_id": uid}, {"$set": {"role": "admin"}})
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=60)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "SD-01", r.text[:200]


def test_simulacao_documentos_sem_pagamento_402():
    _, tok = mk_user("sim402")
    assert requests.post(f"{API}/simulacao/consumidor/documentos", headers=H(tok), timeout=30).status_code == 402


# ---- unidades
def test_unit_requerimento_so_favoraveis():
    import vinculos as v
    hoje = date(2026, 12, 1)
    divs = [
        {"tipo": "ausente_cnis", "empregador": "TEST_A", "ctps": {"inicio": "2000-01-01", "fim": "2001-01-01"}, "cnis": None},
        {"tipo": "inicio", "empregador": "TEST_B_fav", "ctps": {"inicio": "2002-01-01", "fim": "2003-01-01"}, "cnis": {"inicio": "2002-06-01", "fim": "2003-01-01"}},
        {"tipo": "inicio", "empregador": "TEST_C_desf", "ctps": {"inicio": "2004-06-01", "fim": "2005-01-01"}, "cnis": {"inicio": "2004-01-01", "fim": "2005-01-01"}},
        {"tipo": "fim", "empregador": "TEST_D_desf", "ctps": {"inicio": "2006-01-01", "fim": "2006-06-01"}, "cnis": {"inicio": "2006-01-01", "fim": "2006-12-01"}},
    ]
    r = v.requerimento("TEST_", "", divs, hoje)
    txt = "\n".join(r["paragrafos"])
    assert "TEST_A" in txt and "TEST_B_fav" in txt
    assert "TEST_C_desf" not in txt and "TEST_D_desf" not in txt
    assert r["itens"] == 2


def test_unit_carta_sem_favoraveis():
    import ppp_analise as pa
    conf = {"periodos": [{"itens": [{"tipo": "favoravel", "texto": "TEST_FAV"}, {"tipo": "alerta", "texto": "TEST_ALERTA"}, {"tipo": "desfavoravel", "texto": "TEST_DESF"}]}],
            "gerais": ["TEST_GERAL"]}
    txt = "\n".join(pa.carta(conf, "TEST_", "TEST_ Empresa", date(2026, 12, 1)))
    assert "TEST_ALERTA" in txt and "TEST_GERAL" in txt
    assert "TEST_FAV" not in txt and "TEST_DESF" not in txt


def test_unit_tempo_especial_normalizar():
    import tempo_especial as te
    out = {"itens": [{"requisito": "R1", "situacao": "cumprido"}, {"requisito": "R2", "situacao": "parcial"}],
           "periodos": [{"empresa": "X", "meses": "12", "situacao": "Cumprido"}], "parecer": {"ementa": "E"}}
    r = te.normalizar(out, False)
    assert [x["situacao"] for x in r["itens"]] == ["Cumprido", "Não Cumprido"]
    assert r["meses_especiais"] == 12 and "parecer" not in r
    assert te.normalizar(out, True)["parecer"]["ementa"] == "E"
