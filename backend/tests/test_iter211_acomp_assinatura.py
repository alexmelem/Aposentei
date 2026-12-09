"""Iter 211: avisos de acompanhamento só para assinaturas ativas e NÃO canceladas (_assinante / _espaco_assinatura_ativa).
Chama as varreduras direto (import server). As consultas das varreduras são restritas aos dados TEST_ semeados (proxy do db),
para não avisar usuários reais. _push_safe e send_email são substituídos (nada sai de verdade)."""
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
U = {k: f"TEST_u_{k}_{TAG}" for k in ("ativo", "cancel", "sem", "of_ativo", "of_cancel")}
O = {k: f"TEST_of_{k}_{TAG}" for k in ("ativo", "cancel", "sem")}
SRC = ("retirement_alerts", "cartas_entregas", "pedidos_orgao", "docs_aceites", "prazos", "pecas", "prazos_auto",
       "lembretes_planejamento", "ilim_pf_usos", "passos_feitos")
PUSHES, EMAILS = [], []


def _restr(name):
    if name == "subscriptions":
        return {"office_id": {"$in": list(O.values())}}
    return {"user_id": {"$in": list(U.values())}}


class _Coll:
    def __init__(self, c, name):
        self._c, self._n = c, name

    def __getattr__(self, a):
        return getattr(self._c, a)

    def find(self, flt=None, *a, **k):
        if self._n in SRC or self._n == "subscriptions":
            flt = {"$and": [flt or {}, _restr(self._n)]}
        return self._c.find(flt, *a, **k)

    def aggregate(self, pipe, *a, **k):
        if self._n in SRC:
            pipe = [{"$match": _restr(self._n)}] + list(pipe)
        return self._c.aggregate(pipe, *a, **k)


class _DB:
    def __getattr__(self, a):
        return _Coll(getattr(REAL_DB, a), a)

    def __getitem__(self, a):
        return _Coll(REAL_DB[a], a)


def now():
    return datetime.now(timezone.utc)


async def _seed():
    d = REAL_DB
    await d.users.insert_many([{"user_id": u, "name": f"TEST_{k}", "email": f"test_{k}_{TAG}@example.org", "created_at": now()} for k, u in U.items()])
    await d.servico_pedidos.insert_many([
        {"pedido_id": f"TEST_ped_a_{TAG}", "user_id": U["ativo"], "slug": server.ILIM_PF, "status": "pago", "pago_ate": now() + timedelta(days=20), "cancelado_em": None, "created_at": now()},
        {"pedido_id": f"TEST_ped_c_{TAG}", "user_id": U["cancel"], "slug": server.ILIM_PF, "status": "pago", "pago_ate": now() + timedelta(days=20), "cancelado_em": now(), "created_at": now()}])
    await d.offices.insert_many([{"office_id": o, "name": f"TEST_{k}", "kind": "escritorio", "created_at": now(), "active": True, "owner_user_id": U.get("of_" + k, U["sem"])} for k, o in O.items()])
    await d.office_members.insert_many([
        {"office_id": O["ativo"], "user_id": U["of_ativo"], "email": f"test_ofa_{TAG}@example.org", "status": "ativo", "role": "proprietario", "created_at": now()},
        {"office_id": O["cancel"], "user_id": U["of_cancel"], "email": f"test_ofc_{TAG}@example.org", "status": "ativo", "role": "proprietario", "created_at": now()}])
    await d.subscriptions.insert_many([
        {"office_id": O["ativo"], "status": "ativa", "ilimitado": True, "plano": "TEST_plano", "cancelada_em": None},
        {"office_id": O["cancel"], "status": "ativa", "ilimitado": True, "plano": "TEST_plano", "cancelada_em": now()}])


async def _cleanup():
    d, ids, oids = REAL_DB, list(U.values()), list(O.values())
    for c in SRC + ("notifications", "acomp_avisos", "users", "servico_pedidos"):
        await d[c].delete_many({"user_id": {"$in": ids}})
    for c in ("offices", "office_members", "subscriptions", "prazos_auto", "lembretes_planejamento"):
        await d[c].delete_many({"office_id": {"$in": oids}})


@pytest.fixture(scope="module", autouse=True)
def env():
    try:
        RUN(_seed())
    except Exception:
        RUN(_cleanup())
        raise
    orig = (server.db, server._push_safe, server.send_email)

    async def fake_push(uid, *a, **k):
        PUSHES.append(uid)

    async def fake_mail(*a, **k):
        EMAILS.append(k.get("to"))

    server.db, server._push_safe, server.send_email = _DB(), fake_push, fake_mail
    yield
    server.db, server._push_safe, server.send_email = orig
    RUN(_cleanup())


async def _notifs(uid, kind=None):
    q = {"user_id": uid}
    if kind:
        q["kind"] = kind
    return await REAL_DB.notifications.count_documents(q)


def _check(seed_fn, sweep, users, kind, expect):
    """Semeia 1 item por usuário, roda a varredura e confere quem recebeu notificação."""
    RUN(seed_fn())
    before = {k: RUN(_notifs(U[k], kind)) for k in users}
    RUN(sweep())
    got = {k: RUN(_notifs(U[k], kind)) - before[k] for k in users}
    for k in users:
        assert (got[k] > 0) == expect[k], f"{sweep.__name__}: {k} esperado {'aviso' if expect[k] else 'sem aviso'}, veio {got}"


PF = ("ativo", "cancel", "sem", "of_ativo", "of_cancel")
PF_EXP = {"ativo": True, "cancel": False, "sem": False, "of_ativo": True, "of_cancel": False}


# _assinante direto
def test_assinante_helper():
    res = {k: RUN(server._assinante(U[k])) for k in PF}
    assert res == PF_EXP, res
    esp = {k: RUN(server._espaco_assinatura_ativa(O[k])) for k in O}
    assert esp == {"ativo": True, "cancel": False, "sem": False}, esp


def test_retirement_alerts():
    async def s():
        hoje = datetime.now(server.TZ).date().isoformat()
        await REAL_DB.retirement_alerts.insert_many([{"user_id": U[k], "notified": False, "date": hoje, "rule": "TEST"} for k in PF])
    _check(s, server._retirement_alerts_once, PF, "info", PF_EXP)


def test_entregas_sem_resposta():
    async def s():
        await REAL_DB.cartas_entregas.insert_many([{"entrega_id": f"TEST_e_{k}_{TAG}", "user_id": U[k], "para": "rh@x", "enviado_em": now() - timedelta(days=31),
                                                    "respondida_em": None, "aviso_prazo_em": None} for k in PF])
    _check(s, server._entregas_sem_resposta, PF, "prazo", PF_EXP)


def test_pedidos_orgao_cobrar():
    async def s():
        await REAL_DB.pedidos_orgao.insert_many([{"pid": f"TEST_p_{k}_{TAG}", "user_id": U[k], "tipo": "dtc", "at": now() - timedelta(days=31), "cobrado_at": None, "dados": {}} for k in PF])
    _check(s, server._pedidos_orgao_cobrar, PF, "doc_pendente", PF_EXP)


def test_semdocs_lembrar():
    key = next(k for k in server._exg.D if k not in ("cnis", "ppp"))

    async def s():
        await REAL_DB.notifications.delete_many({"user_id": {"$in": list(U.values())}, "kind": "doc_pendente"})
        await REAL_DB.docs_aceites.insert_many([{"user_id": U[k], "slug": f"TEST_slug_{TAG}", "faltando": [key], "lembrete_at": None, "at": now() - timedelta(days=4)} for k in PF])
    _check(s, server._semdocs_lembrar, PF, "doc_pendente", PF_EXP)


def test_prazos_avisar():
    async def s():
        await REAL_DB.notifications.delete_many({"user_id": {"$in": list(U.values())}, "kind": "prazo"})
        dc = (datetime.now(server.TZ).date() - timedelta(days=server.PRAZO_RECURSO_DIAS - 10)).isoformat()
        await REAL_DB.prazos.insert_many([{"user_id": U[k], "tipo": "recurso", "data_carta": dc, "avisos": []} for k in PF])
    _check(s, server._prazos_avisar, PF, "prazo", PF_EXP)


def test_exigencias_avisar():
    async def s():
        await REAL_DB.notifications.delete_many({"user_id": {"$in": list(U.values())}, "kind": "prazo"})
        pa = (datetime.now(server.TZ).date() + timedelta(days=5)).isoformat()
        await REAL_DB.pecas.insert_many([{"peca_id": f"TEST_pc_{k}_{TAG}", "user_id": U[k], "office_id": None,
                                          "exigencias": [{"id": "x1", "prazo_ate": pa, "cumprida_em": None, "avisos": []}]} for k in PF])
    _check(s, server._exigencias_avisar, PF, "prazo", PF_EXP)


def test_prazos_auto_avisar_por_espaco():
    users = ("of_ativo", "of_cancel", "sem")

    async def s():
        await REAL_DB.notifications.delete_many({"user_id": {"$in": list(U.values())}, "kind": "prazo"})
        pr = (datetime.now(server.TZ).date() + timedelta(days=5)).isoformat()
        await REAL_DB.prazos_auto.insert_many([{"office_id": O[k.replace("of_", "")], "user_id": U[k], "numero": f"TEST_{k}", "prazo": pr, "avisos": []} for k in users])
    _check(s, server._prazos_auto_avisar, users, "prazo", {"of_ativo": True, "of_cancel": False, "sem": False})


def test_planejamentos_vencidos():
    async def s():
        rows = [{"user_id": U[k], "office_id": None, "cliente": "", "avisado": False, "proximo": now() - timedelta(days=1)} for k in ("ativo", "cancel", "sem")]
        rows += [{"user_id": U[k], "office_id": O[k.replace("of_", "")], "cliente": "TEST_cli", "avisado": False, "proximo": now() - timedelta(days=1)} for k in ("of_ativo", "of_cancel")]
        await REAL_DB.lembretes_planejamento.insert_many(rows)
    _check(s, server._planejamentos_vencidos, PF, "lembrete", PF_EXP)


def test_acompanhamento_passos():
    async def s():
        await REAL_DB.passos_feitos.insert_many([{"user_id": U[k], "ref": f"TEST_ref_{TAG}", "atualizado_em": now() - timedelta(days=4), "total": 3, "feitos": [1],
                                                  "titulo": "TEST", "url": "/minhas-funcoes"} for k in PF])
    _check(s, server._acompanhamento_once, PF, "acompanhamento", PF_EXP)
    assert set(PUSHES) <= {U["ativo"], U["of_ativo"]}, f"push para não assinante: {set(PUSHES)}"


# Bug achado: usuário SEM e-mail (CPF+PIN) assinante ativo não recebe o lembrete anual (projeção vazia -> "not u")
def test_planejamento_assinante_sem_email():
    async def s():
        await REAL_DB.users.update_one({"user_id": U["ativo"]}, {"$unset": {"email": 1}})
        await REAL_DB.lembretes_planejamento.insert_one({"user_id": U["ativo"], "office_id": None, "cliente": "TEST_semmail", "avisado": False, "proximo": now() - timedelta(days=1)})
    _check(s, server._planejamentos_vencidos, ("ativo",), "lembrete", {"ativo": True})
