"""Iter 212: Aviso de Retorno (_retorno_avisar) — convite gentil, uma vez só, 3 dias após o cancelamento.
Importa server e troca server.db por um proxy que restringe find/aggregate aos ids TEST_ (não avisa usuários reais).
_push_safe e send_email são substituídos (nada sai de verdade). Rodar com -n 0."""
import asyncio
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, "/app/backend")
import server  # noqa: E402

LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)
RUN = LOOP.run_until_complete
REAL_DB = server.db
TAG = uuid.uuid4().hex[:6]
U = {k: f"TEST_u212_{k}_{TAG}" for k in ("volta", "voltou", "recente", "apagando", "of_c", "of_rec", "dois")}
O = {k: f"TEST_of212_{k}_{TAG}" for k in ("c", "rec")}
P = {k: f"TEST_ped212_{k}_{TAG}" for k in ("volta", "voltou_old", "voltou_new", "recente", "apagando", "dois1", "dois2")}
PUSHES, EMAILS = [], []


def now():
    return datetime.now(timezone.utc)


def _restr(name):
    if name == "subscriptions":
        return {"office_id": {"$in": list(O.values())}}
    if name == "offices":
        return {"office_id": {"$in": list(O.values())}}
    return {"user_id": {"$in": list(U.values())}}


class _Coll:
    def __init__(self, c, name):
        self._c, self._n = c, name

    def __getattr__(self, a):
        return getattr(self._c, a)

    def find(self, flt=None, *a, **k):
        return self._c.find({"$and": [flt or {}, _restr(self._n)]}, *a, **k)

    def aggregate(self, pipe, *a, **k):
        return self._c.aggregate([{"$match": _restr(self._n)}] + list(pipe), *a, **k)


class _DB:
    def __getattr__(self, a):
        return _Coll(getattr(REAL_DB, a), a)

    def __getitem__(self, a):
        return _Coll(REAL_DB[a], a)


def _ped(pid, uid, cancel_days, **extra):
    d = {"pedido_id": pid, "user_id": uid, "slug": server.ILIM_PF, "nome": "TEST_ Básico", "status": "pago",
         "pago_ate": now() + timedelta(days=10), "cancelado_em": (now() - timedelta(days=cancel_days)) if cancel_days is not None else None, "created_at": now()}
    d.update(extra)
    return d


async def _seed():
    d = REAL_DB
    await d.users.insert_many([{"user_id": u, "name": f"TEST_{k} Silva", "email": f"test212_{k}_{TAG}@example.org", "created_at": now(),
                                **({"deletion_requested_at": now()} if k == "apagando" else {})} for k, u in U.items()])
    await d.servico_pedidos.insert_many([
        _ped(P["volta"], U["volta"], 5),
        _ped(P["voltou_old"], U["voltou"], 10, pago_ate=now() - timedelta(days=5)),
        _ped(P["voltou_new"], U["voltou"], None, pago_ate=now() + timedelta(days=25)),
        _ped(P["recente"], U["recente"], 1),
        _ped(P["apagando"], U["apagando"], 6),
        _ped(P["dois1"], U["dois"], 40, pago_ate=now() - timedelta(days=30)),
        _ped(P["dois2"], U["dois"], 5)])
    await d.offices.insert_many([{"office_id": O["c"], "name": "TEST_of212_c", "kind": "escritorio", "owner_user_id": U["of_c"], "active": True, "created_at": now()},
                                 {"office_id": O["rec"], "name": "TEST_of212_rec", "kind": "escritorio", "owner_user_id": U["of_rec"], "active": True, "created_at": now()}])
    await d.subscriptions.insert_many([
        {"office_id": O["c"], "status": "ativa", "ilimitado": True, "plano": "TEST_plano", "cancelada_em": now() - timedelta(days=4)},
        {"office_id": O["rec"], "status": "ativa", "ilimitado": True, "plano": "TEST_plano", "cancelada_em": now() - timedelta(days=1)}])


async def _cleanup():
    d, ids, oids = REAL_DB, list(U.values()), list(O.values())
    for c in ("notifications", "acomp_avisos", "users", "ilim_pf_usos", "passos_feitos"):
        await d[c].delete_many({"user_id": {"$in": ids}})
    await d.servico_pedidos.delete_many({"pedido_id": {"$in": list(P.values())}})
    for c in ("offices", "subscriptions"):
        await d[c].delete_many({"office_id": {"$in": oids}})


@pytest.fixture(scope="module", autouse=True)
def env():
    try:
        RUN(_seed())
    except Exception:
        RUN(_cleanup())
        raise
    orig = (server.db, server._push_safe, server.send_email)

    async def fake_push(uid, title, message, action_url):
        PUSHES.append((uid, title, action_url))

    async def fake_mail(*a, **k):
        EMAILS.append((k.get("to"), k.get("subject")))

    server.db, server._push_safe, server.send_email = _DB(), fake_push, fake_mail
    yield
    server.db, server._push_safe, server.send_email = orig
    RUN(_cleanup())


def _n(uid):
    return RUN(REAL_DB.notifications.count_documents({"user_id": uid, "title": "Sentimos a sua falta"}))


# Primeira varredura: quem cancelou há >3 dias recebe UMA notificação + push + e-mail
def test_primeira_execucao():
    RUN(server._retorno_avisar())
    got = {k: _n(u) for k, u in U.items()}
    assert got == {"volta": 1, "voltou": 0, "recente": 0, "apagando": 0, "of_c": 1, "of_rec": 0, "dois": got["dois"]}, got
    n = RUN(REAL_DB.notifications.find_one({"user_id": U["volta"], "title": "Sentimos a sua falta"}, {"_id": 0}))
    assert "continuam guardados" in n.get("message", n.get("body", str(n))), n
    assert (U["volta"], "Sentimos a sua falta", "/ilimitado") in PUSHES
    assert (U["of_c"], "Sentimos a sua falta", "/planos") in PUSHES
    assert (f"test212_volta_{TAG}@example.org", "Sentimos a sua falta — Aposentei!") in EMAILS
    assert (f"test212_of_c_{TAG}@example.org", "Sentimos a sua falta — Aposentei!") in EMAILS
    assert not any(e[0].startswith(f"test212_{k}_") for e in EMAILS for k in ("voltou", "recente", "apagando", "of_rec"))


# Marcação retorno_aviso_em: processados marcados, recentes não
def test_marcacao():
    sp = {p["pedido_id"]: p.get("retorno_aviso_em") for p in RUN(REAL_DB.servico_pedidos.find({"pedido_id": {"$in": list(P.values())}}).to_list(20))}
    assert sp[P["volta"]] and sp[P["voltou_old"]] and sp[P["apagando"]]
    assert sp[P["recente"]] is None and sp[P["voltou_new"]] is None
    sb = {s["office_id"]: s.get("retorno_aviso_em") for s in RUN(REAL_DB.subscriptions.find({"office_id": {"$in": list(O.values())}}).to_list(5))}
    assert sb[O["c"]] and sb[O["rec"]] is None


# Segunda execução (inclusive via _acompanhamento_once) não repete
def test_segunda_execucao_nao_repete():
    pushes, emails = len(PUSHES), len(EMAILS)
    RUN(server._retorno_avisar())
    RUN(server._acompanhamento_once())
    assert _n(U["volta"]) == 1 and _n(U["of_c"]) == 1
    assert len(EMAILS) == emails and len([p for p in PUSHES[pushes:] if p[1] == "Sentimos a sua falta"]) == 0


# Hook: _acompanhamento_once chama _retorno_avisar (recente envelhecido para 4 dias)
def test_hook_acompanhamento_once():
    RUN(REAL_DB.servico_pedidos.update_one({"pedido_id": P["recente"]}, {"$set": {"cancelado_em": now() - timedelta(days=4)}}))
    RUN(server._acompanhamento_once())
    assert _n(U["recente"]) == 1


# Duas assinaturas canceladas do mesmo usuário: deve receber no máximo 1 convite ("sem insistir")
def test_dois_pedidos_cancelados_um_aviso():
    assert _n(U["dois"]) <= 1, f"usuário com 2 pedidos cancelados recebeu {_n(U['dois'])} convites"
