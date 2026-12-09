"""Iter 213: Leitura da carteira x CNIS (prompt + sanitização de 'comparacao' em _motor_ler) e Oferta de Retorno (10% na 1a mensalidade).
In-process (importa server): IA, Asaas, push, e-mail e aviso à equipe são substituídos. Dados TEST_ apagados por id no final. Rodar com -n 0."""
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
import server  # noqa: E402
import motores as mot  # noqa: E402

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)
RUN = LOOP.run_until_complete
REAL_DB = server.db
TAG = uuid.uuid4().hex[:6]
U = {k: f"TEST_u213_{k}_{TAG}" for k in ("volta", "semcpf", "dono")}
OF = f"TEST_of213_{TAG}"
PED_CANCEL = f"TEST_ped213_c_{TAG}"
CALLS, PUSHES, EMAILS, ADMIN = [], [], [], []


def now():
    return datetime.now(timezone.utc)


class _Coll:
    def __init__(self, c, name):
        self._c, self._n = c, name

    def __getattr__(self, a):
        return getattr(self._c, a)

    def find(self, flt=None, *a, **k):
        r = {"office_id": {"$in": [OF]}} if self._n in ("subscriptions", "offices") else {"user_id": {"$in": list(U.values())}}
        return self._c.find({"$and": [flt or {}, r]}, *a, **k)


class _DB:
    def __getattr__(self, a):
        return _Coll(getattr(REAL_DB, a), a)

    def __getitem__(self, a):
        return _Coll(REAL_DB[a], a)


async def _seed():
    await REAL_DB.users.insert_many([{"user_id": u, "name": f"TEST_{k} Souza", "email": f"test213_{k}_{TAG}@example.org", "role": "cliente", "created_at": now(),
                                      **({"cpf": f"9{uuid.uuid4().int % 10**10:010d}"} if k != "semcpf" else {})} for k, u in U.items()])
    await REAL_DB.servico_pedidos.insert_one({"pedido_id": PED_CANCEL, "user_id": U["volta"], "slug": server.ILIM_PF, "nome": "TEST_ Básico", "status": "pago",
                                              "pago_ate": now() - timedelta(days=1), "cancelado_em": now() - timedelta(days=5), "created_at": now() - timedelta(days=40)})
    await REAL_DB.offices.insert_one({"office_id": OF, "name": "TEST_of213", "kind": "escritorio", "owner_user_id": U["dono"], "active": True, "created_at": now()})


async def _cleanup():
    ids = list(U.values())
    for c in ("notifications", "acomp_avisos", "users", "servico_pedidos", "motor_leituras"):
        await REAL_DB[c].delete_many({"user_id": {"$in": ids}})
    await REAL_DB.servico_pedidos.delete_many({"pedido_id": PED_CANCEL})
    for c in ("offices", "subscriptions", "billing_orders"):
        await REAL_DB[c].delete_many({"office_id": OF})


@pytest.fixture(scope="module", autouse=True)
def env():
    RUN(_seed())
    orig = {k: getattr(server, k) for k in ("_push_safe", "send_email", "_asaas", "_asaas_customer", "_notify_admin_bg")}

    async def fake_push(uid, title, message, action_url):
        PUSHES.append((uid, title))

    async def fake_mail(*a, **k):
        EMAILS.append((k.get("to"), k.get("html")))

    async def fake_asaas(method, path, body=None, params=None):
        CALLS.append((method, path, body))
        if path == "/subscriptions":
            return {"id": f"sub_TEST_{uuid.uuid4().hex[:6]}"}
        if path.endswith("/payments") and method == "GET":
            return {"data": [{"id": f"pay_TEST_{uuid.uuid4().hex[:6]}", "dueDate": "2026-12-31", "invoiceUrl": "https://example.org/inv"}]}
        return {"id": "pay_TEST_x"}

    async def fake_cust(u):
        return "cus_TEST"

    server._push_safe, server.send_email, server._asaas, server._asaas_customer = fake_push, fake_mail, fake_asaas, fake_cust
    server._notify_admin_bg = lambda *a, **k: ADMIN.append(a)
    yield
    for k, v in orig.items():
        setattr(server, k, v)
    RUN(_cleanup())


# --- Leitura: prompt de comparação só para esquemas com coluna no_cnis
def test_prompt_leitura_comparacao():
    m = server._motor_de("planejamento-empresario")
    p = mot.prompt_leitura(m, 2)
    assert "no_cnis" in [c["id"] for c in mot.ESQUEMAS[m].get("tabela", [])]
    assert '"comparacao"' in p and "falta_no_cnis" in p and "datas_diferentes" in p and "sem_remuneracao" in p
    sem = [k for k, e in mot.ESQUEMAS.items() if "no_cnis" not in [c["id"] for c in e.get("tabela", [])]]
    assert sem and all("comparacao" not in mot.prompt_leitura(k) for k in sem)


# --- Leitura: _motor_ler devolve 'comparacao' saneada (sem gastar IA)
def test_motor_ler_sanitiza_comparacao(monkeypatch):
    out = {"tipo_documento": "CTPS + CNIS", "dados": {"linhas": [{"empresa": "ACME", "no_cnis": "nao"}]}, "conferencia": [],
           "comparacao": [{"empresa": "ACME LTDA", "inicio": "01/02/1995", "fim": "10/10/2005", "situacao": "falta_no_cnis", "observacao": ""},
                          {"empresa": "BETA", "situacao": "datas_diferentes", "observacao": "X" * 500, "extra": "lixo"},
                          {"empresa": "C", "situacao": "sem_remuneracao"}, {"empresa": "D", "situacao": "confere"},
                          {"empresa": "HACK", "situacao": "invalida"}, "string solta", None, {"empresa": "E"}, {"empresa": 5, "situacao": "confere", "inicio": None}]}

    async def fake_ai(*a, **k):
        return json.dumps(out)

    async def noop(*a, **k):
        return None
    monkeypatch.setattr(server, "_analyze_image_ai", fake_ai)
    monkeypatch.setattr(server, "_cobrar_leitura_ia", noop)
    monkeypatch.setattr(server, "_motor_limite_leitura", noop)
    r = RUN(server._motor_ler("planejamento-empresario", [(b"%PDF-1.4 test", "application/pdf")], {"user_id": U["volta"]}))
    c = r["comparacao"]
    assert [x["situacao"] for x in c] == ["falta_no_cnis", "datas_diferentes", "sem_remuneracao", "confere", "confere"], c
    assert all(set(x) == {"empresa", "inicio", "fim", "situacao", "observacao"} for x in c)
    assert len(c[1]["observacao"]) == 160 and c[4]["empresa"] == "5" and c[4]["inicio"] == ""
    assert r["dados"]["linhas"][0]["empresa"] == "ACME"
    out.pop("comparacao")
    assert RUN(server._motor_ler("planejamento-empresario", [(b"%PDF-1.4 t2", "application/pdf")], {"user_id": U["volta"]}))["comparacao"] == []


# --- Retorno: _retorno_avisar grava desconto_retorno e o convite cita 10%
def test_retorno_avisar_grava_desconto():
    server.db = _DB()
    try:
        RUN(server._retorno_avisar())
    finally:
        server.db = REAL_DB
    u = RUN(REAL_DB.users.find_one({"user_id": U["volta"]}, {"_id": 0, "desconto_retorno": 1}))
    d = u.get("desconto_retorno")
    assert d and d["pct"] == 10 and d["usado_em"] is None, u
    ate = d["ate"] if d["ate"].tzinfo else d["ate"].replace(tzinfo=timezone.utc)
    assert timedelta(days=29, hours=23) < ate - now() <= timedelta(days=30)
    n = RUN(REAL_DB.notifications.find_one({"user_id": U["volta"], "title": "Sentimos a sua falta"}, {"_id": 0}))
    assert n and "10% de desconto na primeira mensalidade" in str(n), n
    assert any(e[0] == f"test213_volta_{TAG}@example.org" and "10%" in e[1] for e in EMAILS)


# --- Retorno: GET /api/consumidor/ilimitado (URL pública) devolve desconto_retorno=10
def test_get_ilimitado_desconto_publico():
    r = requests.get(f"{BASE_URL}/api/consumidor/ilimitado", headers={"Authorization": f"Bearer {server.make_jwt(U['volta'])}"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["ativo"] is False and r.json()["desconto_retorno"] == 10


# --- Retorno: pedido aplica 10% de por_mes uma vez só; segundo pedido sem desconto
def test_pedido_aplica_desconto_uma_vez():
    user = RUN(REAL_DB.users.find_one({"user_id": U["volta"]}, {"_id": 0}))
    pc = server._cob.preco_ciclo("ilim_consumidor", "mensal")
    d1 = RUN(server.ilim_pf_pedido(server.IlimPfIn(plano="ilim_consumidor", ciclo="mensal", forma="PIX"), user))
    esp = round(pc["por_mes"] * 0.10, 2)
    assert d1["desconto_retorno"] == esp and d1["centavos"] == int(round((pc["total"] - esp) * 100)), d1
    puts = [c for c in CALLS if c[0] == "PUT"]
    assert puts and puts[-1][2]["value"] == round(pc["total"] - esp, 2)
    u = RUN(REAL_DB.users.find_one({"user_id": U["volta"]}, {"_id": 0, "desconto_retorno": 1}))
    assert u["desconto_retorno"]["usado_em"] is not None
    RUN(REAL_DB.servico_pedidos.update_one({"pedido_id": d1["pedido_id"]}, {"$set": {"status": "cancelado"}}))
    d2 = RUN(server.ilim_pf_pedido(server.IlimPfIn(plano="ilim_consumidor", ciclo="mensal", forma="PIX"), user))
    assert "desconto_retorno" not in d2 and d2["centavos"] == int(round(pc["total"] * 100)), d2
    r = requests.get(f"{BASE_URL}/api/consumidor/ilimitado", headers={"Authorization": f"Bearer {server.make_jwt(U['volta'])}"}, timeout=30)
    assert r.json()["desconto_retorno"] is None


# --- Retorno (borda): sem CPF o pedido falha 422 — o desconto NÃO deveria ser consumido
def test_pedido_sem_cpf_nao_consome_desconto():
    RUN(REAL_DB.users.update_one({"user_id": U["semcpf"]}, {"$set": {"desconto_retorno": {"pct": 10, "ate": now() + timedelta(days=30), "usado_em": None}}}))
    user = RUN(REAL_DB.users.find_one({"user_id": U["semcpf"]}, {"_id": 0}))
    with pytest.raises(server.HTTPException) as e:
        RUN(server.ilim_pf_pedido(server.IlimPfIn(), user))
    assert e.value.status_code == 422
    u = RUN(REAL_DB.users.find_one({"user_id": U["semcpf"]}, {"_id": 0, "desconto_retorno": 1}))
    assert u["desconto_retorno"]["usado_em"] is None, "desconto de volta consumido apesar do pedido recusado (cpf_obrigatorio)"


# --- Retorno: pedido do dono do escritório sem assinatura ativa ganha item 'desconto' negativo
def test_office_order_desconto():
    RUN(REAL_DB.users.update_one({"user_id": U["dono"]}, {"$set": {"desconto_retorno": {"pct": 10, "ate": now() + timedelta(days=30), "usado_em": None}}}))
    office = RUN(REAL_DB.offices.find_one({"office_id": OF}, {"_id": 0}))
    ctx = {"office": office, "office_id": OF, "user_id": U["dono"], "role": "proprietario"}
    body = server.BillingOrderIn(plano="ilim_escritorio", periodicidade="mensal", forma="PIX")
    o1 = RUN(server.office_billing_order(body, ctx))
    pm = server._cob.preco_ciclo("ilim_escritorio", "mensal")["por_mes"]
    ds = [i for i in o1["itens"] if i["tipo"] == "desconto" and i["codigo"] == "desconto_retorno"]
    assert ds and ds[0]["valor"] == -round(pm * 0.10, 2), o1["itens"]
    assert o1["total"] == round(sum(i["valor"] for i in o1["itens"]), 2) and o1["total"] < sum(i["valor"] for i in o1["itens"] if i["valor"] > 0)
    o2 = RUN(server.office_billing_order(body, ctx))
    assert not [i for i in o2["itens"] if i["codigo"] == "desconto_retorno"]
