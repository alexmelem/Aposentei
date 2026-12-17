# Iter372: Início "semana" (prazos 7 dias + urgência), e-mail de perícia 2 dias antes (_pericia_aviso_2dias), regra escolhida no Tempo.
# Usa /tmp/iter336.json (ui_setup_iter336_apoio.py setup). Agenda plantada direto no Mongo com ag_id TEST_i372_*; limpeza por id.
import asyncio
import sys
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from test_iter363_tempo_historico import API, H, OID, ST, _caso, _per, db, limpeza  # noqa: F401

TZ = ZoneInfo("America/Sao_Paulo")
HOJE = datetime.now(TZ).date()
HA = {"Authorization": f"Bearer {ST['apoio']['token']}"}
HO = {"Authorization": f"Bearer {ST['outro']['token']}"} if ST["outro"].get("token") else None
AG, CLIS = [], []


def _d(n):
    return (HOJE + timedelta(days=n)).isoformat()


def _plant(office_id, data, tipo, client_id=None, **kw):
    ag = f"TEST_i372_{uuid.uuid4().hex[:8]}"
    db.office_agenda.insert_one({"ag_id": ag, "office_id": office_id, "titulo": f"TEST_i372 {tipo} {data}", "data": data, "hora": "09:00", "tipo": tipo,
                                 "status": "marcado", "removido_em": None, "client_id": client_id, "pessoa_nome": None, "local": None, **kw})
    AG.append(ag)
    return ag


def _cli(nome, **kw):
    cid = f"oc_TESTi372{uuid.uuid4().hex[:6]}"
    db.office_clients.insert_one({"client_id": cid, "office_id": OID, "name": f"TEST_i372 {nome}", "deleted_at": None, **kw})
    CLIS.append(cid)
    return cid


def teardown_module():
    for a in AG:
        db.office_agenda.delete_one({"ag_id": a})
    for c in CLIS:
        db.office_clients.delete_one({"client_id": c})


# GET /api/office/pendencias -> semana
class TestSemana:
    def test_semana_urgencia(self):
        cli = _cli("Semana")
        a0 = _plant(OID, _d(0), "prazo", cli)
        a1 = _plant(OID, _d(1), "pericia", cli)
        a3 = _plant(OID, _d(3), "audiencia")
        a5 = _plant(OID, _d(5), "prazo")
        a7 = _plant(OID, _d(7), "prazo")
        x8 = _plant(OID, _d(8), "prazo")
        xat = _plant(OID, _d(2), "atendimento")
        xrem = _plant(OID, _d(2), "prazo", removido_em=datetime.utcnow())
        xst = _plant(OID, _d(2), "prazo", status="concluido")
        xpas = _plant(OID, _d(-1), "prazo")
        xout = _plant(ST["outro"]["office_id"], _d(2), "prazo")
        r = requests.get(f"{API}/office/pendencias", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert {"hoje", "amanha", "semana"} <= set(d)
        by = {x["ag_id"]: x for x in d["semana"]}
        for x in (x8, xat, xrem, xst, xpas, xout):
            assert x not in by, x
        assert (by[a0]["faltam"], by[a0]["urgencia"]) == (0, "alta")
        assert (by[a1]["faltam"], by[a1]["urgencia"]) == (1, "alta")
        assert (by[a3]["faltam"], by[a3]["urgencia"]) == (3, "media")
        assert (by[a5]["faltam"], by[a5]["urgencia"]) == (5, "baixa")
        assert (by[a7]["faltam"], by[a7]["urgencia"]) == (7, "baixa")
        assert by[a0]["cliente"] == "TEST_i372 Semana" and by[a1]["tipo"] == "pericia"
        datas = [x["data"] for x in d["semana"]]
        assert datas == sorted(datas)
        # hoje/amanhã continuam
        assert a0 in [x["ag_id"] for x in d["hoje"]] and a1 in [x["ag_id"] for x in d["amanha"]]

    def test_semana_apoio_and_anon(self):
        assert requests.get(f"{API}/office/pendencias", headers=HA, timeout=30).status_code == 200
        assert requests.get(f"{API}/office/pendencias", timeout=30).status_code in (401, 403)


# _pericia_aviso_2dias (chamada direta)
class TestAvisoPericia:
    def test_aviso_2dias(self):
        sys.path.insert(0, "/app/backend")
        import server  # noqa
        c_mail = _cli("ComEmail", email="delivered@resend.dev")
        c_cont = _cli("ComContato", email=None, contact="delivered@resend.dev")
        c_sem = _cli("SemEmail", email=None, contact="(11) 99999-0000")
        a_mail = _plant(OID, _d(2), "pericia", c_mail, local="APS Centro")
        a_cont = _plant(OID, _d(2), "pericia", c_cont)
        a_sem = _plant(OID, _d(2), "pericia", c_sem)
        a_3d = _plant(OID, _d(3), "pericia", c_mail)
        a_prazo = _plant(OID, _d(2), "prazo", c_mail)
        sent = []
        orig = server.send_email

        async def spy(**kw):
            sent.append(kw)
            return await orig(**kw)

        async def run():
            server.send_email = spy
            try:
                await server._pericia_aviso_2dias()
                n1 = len(sent)
                await server._pericia_aviso_2dias()
                return n1, len(sent)
            finally:
                server.send_email = orig
        n1, n2 = asyncio.run(run())
        mine = [s for s in sent if s["to"] == "delivered@resend.dev"]
        assert len(mine) == 2, sent
        assert n1 == n2, "reenvio na segunda chamada"
        assert "2 dias" in mine[0]["subject"] and "O que levar" in mine[0]["html"]
        g = {a: db.office_agenda.find_one({"ag_id": a}, {"_id": 0}) for a in (a_mail, a_cont, a_sem, a_3d, a_prazo)}
        assert g[a_mail]["aviso2d_em"] and g[a_mail]["aviso2d_enviado"] is True
        assert g[a_cont]["aviso2d_em"] and g[a_cont]["aviso2d_enviado"] is True
        assert g[a_sem]["aviso2d_em"] and g[a_sem]["aviso2d_enviado"] is False
        assert not g[a_3d].get("aviso2d_em") and not g[a_prazo].get("aviso2d_em")


# PUT /api/casos/{id}/periodos/regra
class TestRegra:
    def test_regra_salva(self):
        _, cid = _caso("i372 Regra")
        r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30,
                         json=_per([{"pid": "v1", "inicio": "2000-01-01", "fim": "2024-06-30", "empresa": "TEST i372", "tipo": "comum"}]))
        assert r.status_code == 200, r.text
        r = requests.put(f"{API}/casos/{cid}/periodos/regra", headers=H, json={"regra": "Regra de pontos", "to": "x@x.com"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["regra_escolhida"] == "Regra de pontos"
        g = requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()
        assert g["regra_escolhida"] == "Regra de pontos" and len(g["periodos"]) == 1
        # apoio pode; limpar; tamanho; caso de outro
        assert requests.put(f"{API}/casos/{cid}/periodos/regra", headers=HA, json={"regra": ""}, timeout=30).status_code == 200
        assert requests.get(f"{API}/casos/{cid}/periodos", headers=H, timeout=30).json()["regra_escolhida"] == ""
        assert requests.put(f"{API}/casos/{cid}/periodos/regra", headers=H, json={"regra": "x" * 161}, timeout=30).status_code == 422
        assert requests.put(f"{API}/casos/{cid}/periodos/regra", json={"regra": "a"}, timeout=30).status_code in (401, 403)
        if HO:
            assert requests.put(f"{API}/casos/{cid}/periodos/regra", headers=HO, json={"regra": "a"}, timeout=30).status_code == 404

    def test_regra_caso_inexistente(self):
        r = requests.put(f"{API}/casos/cs_naoexiste999/periodos/regra", headers=H, json={"regra": "a"}, timeout=30)
        assert r.status_code == 404
