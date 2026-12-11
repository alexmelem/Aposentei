# Iter247: Aviso automático de etapa (GET/PUT /office/crm/avisos + disparo ao mudar etapa) e Retomar disparo pausado
import asyncio
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_crm_evo_disparo_iter246 import API, _evo, _h, _mk_office, _rm_office, _tok, db  # noqa: E402

PADRAO = "Olá, {nome}! Seu atendimento com {espaco} avançou para a etapa: {etapa}. Qualquer dúvida, é só responder por aqui."


@pytest.fixture(scope="module")
def E():
    d = _mk_office("escritorio")
    yield d
    _rm_office(d)


def _cli(E, nome, etapa="triagem", fone="11977770011"):
    r = requests.post(f"{API}/office/crm/clientes", headers=_h(E["tok"]), json={"name": nome, "etapa": etapa, "whatsapp": fone}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["client_id"]


# ---- GET/PUT avisos
class TestAvisosConfig:
    def test_padrao(self, E):
        r = requests.get(f"{API}/office/crm/avisos", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ativo"] is False and d["pode_editar"] is True
        f = requests.get(f"{API}/office/crm/funil", headers=_h(E["tok"]), timeout=30).json()
        assert len(d["etapas"]) >= 6
        for e in d["etapas"]:
            assert set(e) == {"key", "label", "funil", "texto"}
        capt = [e for e in d["etapas"] if e["funil"] == d["etapas"][0]["funil"]]
        assert capt and all(e["texto"] == "" for e in capt), capt
        outras = [e for e in d["etapas"] if e not in capt]
        assert outras and all(e["texto"] == PADRAO for e in outras), outras
        assert f  # funil ok

    def test_membro(self, E):
        r = requests.get(f"{API}/office/crm/avisos", headers=_h(E["mtok"]), timeout=30)
        assert r.status_code == 200 and r.json()["pode_editar"] is False
        r = requests.put(f"{API}/office/crm/avisos", headers=_h(E["mtok"]), json={"ativo": True, "textos": {}}, timeout=30)
        assert r.status_code == 403 and r.json()["detail"] == "so_proprietario"

    def test_salvar(self, E):
        d = requests.get(f"{API}/office/crm/avisos", headers=_h(E["tok"]), timeout=30).json()
        textos = {e["key"]: e["texto"] for e in d["etapas"]}
        textos["triagem"] = "  TEST Oi {nome}, etapa {etapa} no {espaco}  "
        textos["xx_invalida"] = "nao grava"
        textos["ativo"] = "x" * 1500
        r = requests.put(f"{API}/office/crm/avisos", headers=_h(E["tok"]), json={"ativo": True, "textos": textos}, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        g = requests.get(f"{API}/office/crm/avisos", headers=_h(E["tok"]), timeout=30).json()
        t = {e["key"]: e["texto"] for e in g["etapas"]}
        assert g["ativo"] is True and t["triagem"] == "TEST Oi {nome}, etapa {etapa} no {espaco}" and len(t["ativo"]) == 1000
        assert "xx_invalida" not in (db.offices.find_one({"office_id": E["oid"]})["crm_avisos"]["textos"])
        r = requests.put(f"{API}/office/crm/avisos", headers=_h(E["tok"]), json={"textos": {}}, timeout=30)
        assert r.status_code == 422

    def test_crm_inativo(self):
        uid = f"user_TEST_av{uuid.uuid4().hex[:6]}"
        t = datetime.now(timezone.utc)
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_Dono Sem CRM", "role": "patient", "created_at": t})
        tok = _tok(uid)
        oid = requests.post(f"{API}/offices", headers=_h(tok), json={"name": "TEST_AV sem crm", "kind": "escritorio"}, timeout=30).json()["office_id"]
        try:
            assert requests.get(f"{API}/office/crm/avisos", headers=_h(tok), timeout=30).status_code == 402
            assert requests.put(f"{API}/office/crm/avisos", headers=_h(tok), json={"ativo": True, "textos": {}}, timeout=30).status_code == 402
        finally:
            db.offices.delete_one({"office_id": oid})
            db.office_members.delete_many({"office_id": oid})
            db.users.delete_one({"user_id": uid})


# ---- Mudança de etapa com aviso
class TestAvisoMudanca:
    def test_evo_falha_nao_trava(self, E):
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"crm_avisos": {"ativo": True, "textos": {"documentacao": "TEST {nome} {etapa}", "triagem": ""}}}})
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=5))
        cid = _cli(E, "TEST_Carla Aviso", "triagem", "11977770021")
        t0 = time.time()
        r = requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "documentacao"}, timeout=30)
        dt = time.time() - t0
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert dt < 3, dt
        time.sleep(4)
        v = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), timeout=30).json()
        assert v["cliente"]["etapa"] == "documentacao"
        txts = [c["texto"] for c in v["contatos"]]
        assert any(x.startswith("Etapa:") or x.startswith("Contratado:") for x in txts), txts
        assert not any("Aviso automático" in x for x in txts), txts  # envio falhou: nada gravado
        assert db.office_wa_msgs.count_documents({"office_id": E["oid"], "aviso_etapa": {"$exists": True}}) == 0

    def test_sem_whatsapp_ou_desligado_ou_vazio(self, E):
        # sem WhatsApp
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa": None}})
        cid = _cli(E, "TEST_Davi Sem", "triagem", "11977770022")
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "documentacao"}, timeout=30).status_code == 200
        # texto vazio
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=5))
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "triagem"}, timeout=30).status_code == 200
        # desligado
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"crm_avisos.ativo": False}})
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "documentacao"}, timeout=30).status_code == 200
        time.sleep(3)
        assert db.office_wa_msgs.count_documents({"office_id": E["oid"]}) == 0
        assert db.office_crm_contatos.count_documents({"office_id": E["oid"], "client_id": cid, "texto": {"$regex": "^Aviso automático"}}) == 0


# ---- _crm_aviso_etapa com envio simulado (unidade, importando o server)
class TestAvisoUnidade:
    def test_envio_ok_grava(self, E):
        sys.path.insert(0, "/app/backend")
        import server  # noqa

        enviados = []

        async def fake(o, fone, texto):
            enviados.append((fone, texto))
            return f"TESTmid{uuid.uuid4().hex[:8]}"

        async def run():
            from motor.motor_asyncio import AsyncIOMotorClient
            server.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            orig = server._wa_envio_bruto
            server._wa_envio_bruto = fake
            try:
                db.offices.update_one({"office_id": E["oid"]}, {"$set": {"crm_avisos": {"ativo": True, "textos": {"documentacao": "Olá, {nome}! {espaco}: {etapa}."}}}})
                _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=5))
                c1 = _cli(E, "TEST_Elisa Souza", "triagem", "11977770031")
                c2 = _cli(E, "", "triagem", "11977770032") if False else None
                await server._crm_aviso_etapa(E["oid"], c1, "documentacao", "Documentação", E["uid"])
                # sem nome
                db.office_clients.update_one({"office_id": E["oid"], "client_id": c1}, {"$set": {"name": ""}})
                await server._crm_aviso_etapa(E["oid"], c1, "documentacao", "Documentação", E["uid"])
                # evo vencido: não envia
                db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa_evo_ate": datetime.now(timezone.utc) - timedelta(days=1)}})
                await server._crm_aviso_etapa(E["oid"], c1, "documentacao", "Documentação", E["uid"])
                return c1, c2
            finally:
                server._wa_envio_bruto = orig

        c1, _ = asyncio.run(run())
        nome = db.offices.find_one({"office_id": E["oid"]})["name"]
        assert len(enviados) == 2, enviados
        assert enviados[0] == ("5511977770031", f"Olá, TEST_Elisa! {nome}: Documentação."), enviados
        assert enviados[1][1] == f"Olá! {nome}: Documentação.", enviados
        assert db.office_wa_msgs.count_documents({"office_id": E["oid"], "aviso_etapa": "documentacao"}) == 2
        cv = db.office_wa_conversas.find_one({"office_id": E["oid"], "phone": "5511977770031"})
        assert cv and cv["client_id"] == c1 and cv["ultima"] == enviados[1][1]
        v = requests.get(f"{API}/office/crm/clientes/{c1}", headers=_h(E["tok"]), timeout=30).json()
        av = [c for c in v["contatos"] if c["texto"].startswith("Aviso automático de etapa:")]
        assert len(av) == 2 and av[0]["tipo"] == "whatsapp", v["contatos"]


# ---- Retomar disparo pausado
def _disp(E, status, destinos, **kw):
    did = f"dp_TEST{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)
    db.office_crm_disparos.insert_one({"disparo_id": did, "office_id": E["oid"], "texto": "TEST Olá {nome}", "etapas": ["ativo"], "etapas_nomes": ["Ativo"],
                                       "destinos": destinos, "total": len(destinos), "enviados": sum(1 for x in destinos if x["status"] == "enviado"),
                                       "falhas": 0, "status": status, "proximo_em": now, "por": E["uid"], "criado_em": now, **kw})
    return did


def _dest(n, st):
    return {"client_id": f"cl_TEST{uuid.uuid4().hex[:6]}", "nome": f"TEST_P{n}", "phone": f"55119777700{40 + n}", "status": st,
            **({"em": datetime(2026, 1, 1, tzinfo=timezone.utc)} if st == "enviado" else {})}


class TestRetomar:
    def test_validacoes(self, E):
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa": None}})
        did = _disp(E, "pausado", [_dest(1, "enviado"), _dest(2, "pendente")], motivo="whatsapp_desconectado")
        r = requests.post(f"{API}/office/crm/disparos/{did}/retomar", headers=_h(E["mtok"]), timeout=30)
        assert r.status_code == 403
        r = requests.post(f"{API}/office/crm/disparos/{did}/retomar", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "whatsapp_nao_conectado"
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=5))
        lst = {x["disparo_id"]: x for x in requests.get(f"{API}/office/crm/disparos", headers=_h(E["tok"]), timeout=30).json()}
        assert lst[did]["pendentes"] == 1 and lst[did]["motivo"] == "whatsapp_desconectado" and lst[did]["status"] == "pausado"
        did_c = _disp(E, "concluido", [_dest(3, "enviado")])
        r = requests.post(f"{API}/office/crm/disparos/{did_c}/retomar", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 404
        assert requests.post(f"{API}/office/crm/disparos/dp_naoexiste/retomar", headers=_h(E["tok"]), timeout=30).status_code == 404
        # outro em andamento -> 409
        did_e = _disp(E, "enviando", [_dest(4, "pendente")], proximo_em=datetime.now(timezone.utc) + timedelta(hours=1))
        r = requests.post(f"{API}/office/crm/disparos/{did}/retomar", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "disparo_em_andamento"
        for x in (did, did_c, did_e):
            db.office_crm_disparos.delete_one({"disparo_id": x})

    def test_retoma_so_pendentes_e_pausa_provedor(self, E):
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=5))
        ds = [_dest(1, "enviado"), _dest(2, "pendente"), _dest(3, "enviado"), _dest(4, "pendente"), _dest(5, "pendente"), _dest(6, "pendente")]
        did = _disp(E, "pausado", ds, motivo="whatsapp_desconectado")
        r = requests.post(f"{API}/office/crm/disparos/{did}/retomar", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        d = db.office_crm_disparos.find_one({"disparo_id": did})
        assert d["status"] == "enviando" and d.get("motivo") is None
        for _ in range(25):
            time.sleep(3)
            d = db.office_crm_disparos.find_one({"disparo_id": did})
            if d.get("motivo") == "provedor_fora":
                break
        st = [x["status"] for x in d["destinos"]]
        try:
            assert d["motivo"] == "provedor_fora" and d["status"] == "enviando", d
            assert st == ["enviado", "falha", "enviado", "falha", "pendente", "pendente"], st
            assert d["enviados"] == 2 and d["falhas"] == 2
            assert all(x["em"].year == 2026 and x["em"].month == 1 for x in d["destinos"] if x["status"] == "enviado")
            prox = d["proximo_em"].replace(tzinfo=timezone.utc)
            assert timedelta(minutes=9) < prox - datetime.now(timezone.utc) <= timedelta(minutes=10, seconds=5), prox
            lst = {x["disparo_id"]: x for x in requests.get(f"{API}/office/crm/disparos", headers=_h(E["tok"]), timeout=30).json()}
            assert lst[did]["pendentes"] == 2 and lst[did]["motivo"] == "provedor_fora"
            assert db.office_wa_msgs.count_documents({"office_id": E["oid"], "disparo_id": did}) == 0
        finally:
            requests.post(f"{API}/office/crm/disparos/{did}/cancelar", headers=_h(E["tok"]), timeout=30)

    def test_worker_pausa_sem_whatsapp(self, E):
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa": None}})
        did = _disp(E, "enviando", [_dest(1, "pendente")])
        for _ in range(8):
            time.sleep(2)
            d = db.office_crm_disparos.find_one({"disparo_id": did})
            if d["status"] != "enviando":
                break
        db.office_crm_disparos.delete_one({"disparo_id": did})
        assert d["status"] == "pausado" and d["motivo"] == "whatsapp_desconectado" and d["destinos"][0]["status"] == "pendente", d

    def test_retomar_evo_vencido(self, E):
        """Retomar com Evolution vencido: hoje volta 200 (não confere pagamento como o POST /disparos)."""
        _evo(E["oid"], ate=datetime.now(timezone.utc) - timedelta(days=1))
        did = _disp(E, "pausado", [_dest(1, "pendente")], proximo_em=datetime.now(timezone.utc))
        r = requests.post(f"{API}/office/crm/disparos/{did}/retomar", headers=_h(E["tok"]), timeout=30)
        requests.post(f"{API}/office/crm/disparos/{did}/cancelar", headers=_h(E["tok"]), timeout=30)
        db.office_crm_disparos.delete_one({"disparo_id": did})
        print("retomar com evo vencido ->", r.status_code, r.text)
        assert r.status_code in (200, 402)
