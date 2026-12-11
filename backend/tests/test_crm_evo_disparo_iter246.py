# Iter246: funis com Pós-atendimento, WhatsApp Evolution (sem servidor), cobrança _evo_pago, webhook Evolution e disparo em massa
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _mk_office(kind, creditos=20, role="patient"):
    uid = f"user_TEST_ev{uuid.uuid4().hex[:6]}"
    mem = f"user_TEST_em{uuid.uuid4().hex[:6]}"
    t = datetime.now(timezone.utc)
    for u, n, r in ((uid, "TEST_Dono Evo", role), (mem, "TEST_Membro Evo", "patient")):
        db.users.insert_one({"user_id": u, "email": f"{u.lower()}@exemplo.com", "name": n, "role": r, "created_at": t,
                             "ia_consent_at": t, "ia_consent_versao": "ia-v1-2026-12"})
    tok = _tok(uid)
    r = requests.post(f"{API}/offices", headers=_h(tok), json={"name": f"TEST_EV {kind}", "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    db.office_members.insert_one({"office_id": oid, "user_id": mem, "email": f"{mem.lower()}@exemplo.com", "name": "TEST_Membro Evo",
                                  "role": "advogado", "status": "ativo", "created_at": t})
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": creditos, "bonus": 0,
                                 "quantidade": creditos, "valor_pago": 0.0, "origem": "TEST_iter246", "ativo": True, "expira_em": None, "paid_at": t, "at": t})
    a = requests.post(f"{API}/office/crm/ativar", headers=_h(tok), timeout=30)
    assert a.status_code == 200, a.text
    return {"uid": uid, "tok": tok, "oid": oid, "mem": mem, "mtok": _tok(mem), "gid": gid}


def _rm_office(d):
    oid = d["oid"]
    cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
    for col in ("office_clients", "office_crm_contatos", "office_crm_cobrancas", "office_wa_msgs", "office_wa_conversas", "office_crm_disparos",
                "office_crm_tarefas", "office_members"):
        db[col].delete_many({"office_id": oid})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.credit_grants.delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid})
    db.users.delete_many({"user_id": {"$in": [d["uid"], d["mem"]]}})


def _saldo(oid):
    return sum(g["quantidade"] for g in db.credit_grants.find({"office_id": oid, "ativo": True}))


def _evo(oid, ate=None, renovar=True, seg=None):
    seg = seg or f"TESTseg{uuid.uuid4().hex[:8]}"
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"provedor": "evolution", "instance": f"aposentei_{oid}", "segredo": seg},
                                                       "wa_evo_ate": ate, "wa_evo_renovar": renovar}})
    return seg


@pytest.fixture(scope="module")
def E():
    d = _mk_office("escritorio")
    yield d
    _rm_office(d)


# ---- Funis: 3 por perfil, Pós-atendimento, contratado_em só na primeira vez
class TestFunis:
    def test_escritorio_funis(self, E):
        r = requests.get(f"{API}/office/crm/funil", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        f = {x["key"]: x for x in r.json()["funis"]}
        assert list(f) == ["captacao", "trabalho", "pos"]
        assert f["pos"]["label"] == "Pós-atendimento"
        assert [(e["key"], e["label"]) for e in f["pos"]["etapas"]] == [("ativo", "Clientes ativos"), ("concluido", "Processos finalizados")]
        assert "concluido" not in [e["key"] for e in f["trabalho"]["etapas"]]

    @pytest.mark.parametrize("kind,lbl,a,c", [("contabil", "Relacionamento", "Clientes ativos", "Contratos encerrados"),
                                              ("empresa", "Histórico", "Colaboradores ativos", "Casos finalizados")])
    def test_outros_perfis(self, kind, lbl, a, c):
        d = _mk_office(kind)
        try:
            f = {x["key"]: x for x in requests.get(f"{API}/office/crm/funil", headers=_h(d["tok"]), timeout=30).json()["funis"]}
            assert f["pos"]["label"] == lbl
            assert [e["label"] for e in f["pos"]["etapas"]] == [a, c]
        finally:
            _rm_office(d)

    def test_concluido_antigo_em_pos(self, E):
        cid = f"oc_TEST{uuid.uuid4().hex[:8]}"
        db.office_clients.insert_one({"office_id": E["oid"], "client_id": cid, "name": "TEST_Antigo", "etapa": "concluido",
                                      "created_by": E["uid"], "created_at": datetime.now(timezone.utc)})
        r = requests.get(f"{API}/office/crm/funil", headers=_h(E["tok"]), timeout=30).json()
        c = next((x for x in r["clientes"] if x["client_id"] == cid), None)
        assert c and c["funil"] == "pos" and c["etapa_nome"] == "Processos finalizados"
        db.office_clients.delete_one({"client_id": cid})

    def test_contratado_em_primeira_vez(self, E):
        cid = requests.post(f"{API}/office/crm/clientes", headers=_h(E["tok"]), json={"name": "TEST_Contrat", "etapa": "triagem"}, timeout=30).json()["client_id"]
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "ativo"}, timeout=30).status_code == 200
        c1 = db.office_clients.find_one({"client_id": cid})["contratado_em"]
        assert c1 is not None
        time.sleep(1)
        requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "triagem"}, timeout=30)
        requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(E["tok"]), json={"etapa": "documentacao"}, timeout=30)
        assert db.office_clients.find_one({"client_id": cid})["contratado_em"] == c1


# ---- Evolution sem servidor configurado
class TestEvolution:
    def test_estado_sem_conexao(self, E):
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa": None}})
        j = requests.get(f"{API}/office/whatsapp", headers=_h(E["tok"]), timeout=30).json()
        # iter247: EVOLUTION_API_URL/KEY agora existem no .env (servidor ainda inválido) -> evolution_disponivel acompanha o ambiente
        assert isinstance(j["evolution_disponivel"], bool)
        assert j["evo_custo"] == 2 and j["provedor"] is None and j["configurado"] is False

    def test_conectar_indisponivel(self, E):
        r = requests.post(f"{API}/office/whatsapp/evolution", headers=_h(E["tok"]), timeout=30)
        # sem servidor -> 409 evolution_indisponivel; servidor salvo que não é Evolution -> 424 whatsapp_indisponivel
        assert (r.status_code, r.json()["detail"]) in ((409, "evolution_indisponivel"), (424, "whatsapp_indisponivel")), r.text
        assert requests.post(f"{API}/office/whatsapp/evolution", headers=_h(E["mtok"]), timeout=30).status_code == 403

    def test_webhook_evolution(self, E):
        seg = _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=10))
        url = f"{API}/whatsapp/entrada/{E['oid']}/{seg}"
        mid = f"TESTevo{uuid.uuid4().hex[:6]}"
        ts = int(time.time())
        p = {"event": "messages.upsert", "instance": f"aposentei_{E['oid']}", "data": {"key": {"remoteJid": "5511999990000@s.whatsapp.net", "fromMe": False, "id": mid},
                                                                                       "pushName": "TEST Evo Pessoa", "message": {"conversation": "oi"}, "messageTimestamp": ts}}
        assert requests.post(url, json=p, timeout=30).status_code == 200
        assert requests.post(url, json=p, timeout=30).status_code == 200  # duplicado
        assert db.office_wa_msgs.count_documents({"office_id": E["oid"], "msg_id": mid}) == 1
        cv = db.office_wa_conversas.find_one({"office_id": E["oid"], "phone": "5511999990000"})
        assert cv and cv["nome"] == "TEST Evo Pessoa" and cv["ultima"] == "oi" and cv["nao_lidas"] == 1
        assert int(db.office_wa_msgs.find_one({"msg_id": mid})["em"].replace(tzinfo=timezone.utc).timestamp()) == ts
        # extendedTextMessage + @lid usa remoteJidAlt
        p2 = {"event": "MESSAGES_UPSERT", "data": {"key": {"remoteJid": "1234567@lid", "remoteJidAlt": "5521988887777@s.whatsapp.net", "fromMe": False, "id": mid + "b"},
                                                  "message": {"extendedTextMessage": {"text": "olá lid"}}, "messageTimestamp": ts}}
        requests.post(url, json=p2, timeout=30)
        assert db.office_wa_conversas.find_one({"office_id": E["oid"], "phone": "5521988887777"})["ultima"] == "olá lid"
        # grupo ignorado
        p3 = {"event": "messages.upsert", "data": {"key": {"remoteJid": "120363000@g.us", "fromMe": False, "id": mid + "g"}, "message": {"conversation": "grupo"}}}
        requests.post(url, json=p3, timeout=30)
        assert db.office_wa_msgs.count_documents({"office_id": E["oid"], "msg_id": mid + "g"}) == 0
        # segredo errado
        assert requests.post(f"{API}/whatsapp/entrada/{E['oid']}/errado", json=p, timeout=30).status_code == 404

    def test_estado_evolution_pago_futuro(self, E):
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=10))
        antes = _saldo(E["oid"])
        j = requests.get(f"{API}/office/whatsapp", headers=_h(E["tok"]), timeout=30).json()
        assert j["provedor"] == "evolution" and j["configurado"] is True and j.get("erro") is True and not j.get("sem_credito")
        assert _saldo(E["oid"]) == antes

    def test_cobra_uma_vez(self, E):
        _evo(E["oid"], ate=datetime.now(timezone.utc) - timedelta(days=1), renovar=True)
        antes = _saldo(E["oid"])
        j = requests.get(f"{API}/office/whatsapp", headers=_h(E["tok"]), timeout=30).json()
        assert not j.get("sem_credito")
        assert _saldo(E["oid"]) == antes - 2
        requests.get(f"{API}/office/whatsapp", headers=_h(E["tok"]), timeout=30)
        assert _saldo(E["oid"]) == antes - 2
        assert db.office_crm_cobrancas.count_documents({"office_id": E["oid"], "tipo": "whatsapp_evolution"}) == 1
        o = db.offices.find_one({"office_id": E["oid"]})
        assert o["wa_evo_ate"].replace(tzinfo=timezone.utc) > datetime.now(timezone.utc) + timedelta(days=29)

    def test_renovar_false_nao_cobra(self, E):
        _evo(E["oid"], ate=datetime.now(timezone.utc) - timedelta(days=1), renovar=False)
        antes = _saldo(E["oid"])
        j = requests.get(f"{API}/office/whatsapp", headers=_h(E["tok"]), timeout=30).json()
        assert j.get("sem_credito") is True and _saldo(E["oid"]) == antes

    def test_sem_saldo(self):
        d = _mk_office("escritorio", creditos=2)  # ativar consome 2
        try:
            ate = datetime.now(timezone.utc) - timedelta(days=1)
            _evo(d["oid"], ate=ate)
            j = requests.get(f"{API}/office/whatsapp", headers=_h(d["tok"]), timeout=30).json()
            assert j.get("sem_credito") is True
            o = db.offices.find_one({"office_id": d["oid"]})
            assert abs((o["wa_evo_ate"].replace(tzinfo=timezone.utc) - ate).total_seconds()) < 1
            assert db.office_crm_cobrancas.count_documents({"office_id": d["oid"], "tipo": "whatsapp_evolution"}) == 0
        finally:
            _rm_office(d)

    def test_isento_nao_paga(self):
        d = _mk_office("escritorio", role="admin")
        try:
            _evo(d["oid"], ate=None)
            antes = _saldo(d["oid"])
            j = requests.get(f"{API}/office/whatsapp", headers=_h(d["tok"]), timeout=30).json()
            assert j["evo_custo"] == 0 and not j.get("sem_credito") and _saldo(d["oid"]) == antes
        finally:
            _rm_office(d)


# ---- Disparo em massa
class TestDisparo:
    def test_sem_whatsapp_e_validacoes(self, E):
        db.offices.update_one({"office_id": E["oid"]}, {"$set": {"wa": None}})
        r = requests.post(f"{API}/office/crm/disparos", headers=_h(E["tok"]), json={"texto": "Olá {nome}, tudo bem?", "etapas": ["ativo"]}, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "whatsapp_nao_conectado"
        r = requests.post(f"{API}/office/crm/disparos", headers=_h(E["tok"]), json={"texto": "Olá {nome}, tudo bem?", "etapas": ["xx"]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "etapa_invalida"
        r = requests.post(f"{API}/office/crm/disparos", headers=_h(E["mtok"]), json={"texto": "Olá {nome}, tudo bem?", "etapas": ["ativo"]}, timeout=30)
        assert r.status_code == 403
        assert requests.get(f"{API}/office/crm/disparos", headers=_h(E["mtok"]), timeout=30).status_code == 403
        r = requests.post(f"{API}/office/crm/disparos", headers=_h(E["tok"]), json={"texto": "oi", "etapas": ["ativo"]}, timeout=30)
        assert r.status_code == 422

    def test_fluxo_completo(self, E):
        h = _h(E["tok"])
        for nm, ph in (("TEST_Ana Ativa", "11977770001"), ("TEST_Bruno Ativo", "5511977770002"), ("TEST_Sem Fone", "")):
            assert requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": nm, "etapa": "ativo", "whatsapp": ph}, timeout=30).status_code == 200
        p = requests.get(f"{API}/office/crm/disparos/previa?etapas=ativo,concluido", headers=h, timeout=30).json()
        assert p["total"] == 2 and p["sem_whatsapp"] == 1 and set(p["nomes"]) == {"TEST_Ana Ativa", "TEST_Bruno Ativo"}
        _evo(E["oid"], ate=datetime.now(timezone.utc) + timedelta(days=10))
        r = requests.post(f"{API}/office/crm/disparos", headers=h, json={"texto": "TEST Olá {nome}, novidade!", "etapas": ["triagem"]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "sem_destinatarios"
        r = requests.post(f"{API}/office/crm/disparos", headers=h, json={"texto": "TEST Olá {nome}, novidade!", "etapas": ["ativo"]}, timeout=30)
        assert r.status_code == 200, r.text
        did = r.json()["disparo_id"]
        assert r.json()["total"] == 2
        r2 = requests.post(f"{API}/office/crm/disparos", headers=h, json={"texto": "TEST Olá {nome}, novidade!", "etapas": ["ativo"]}, timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"] == "disparo_em_andamento"
        fim = None
        for _ in range(20):
            time.sleep(3)
            fim = next(x for x in requests.get(f"{API}/office/crm/disparos", headers=h, timeout=30).json() if x["disparo_id"] == did)
            if fim["status"] != "enviando":
                break
        assert fim["status"] == "concluido" and fim["falhas"] == 2 and fim["enviados"] == 0, fim
        assert set(fim["falhas_nomes"]) == {"TEST_Ana Ativa", "TEST_Bruno Ativo"}
        dd = db.office_crm_disparos.find_one({"disparo_id": did})
        ems = sorted(x["em"] for x in dd["destinos"])
        gap = (ems[1] - ems[0]).total_seconds()
        assert 5 <= gap <= 16, gap
        # cancelar
        r = requests.post(f"{API}/office/crm/disparos", headers=h, json={"texto": "TEST Segundo {nome}", "etapas": ["ativo"]}, timeout=30)
        did2 = r.json()["disparo_id"]
        assert requests.post(f"{API}/office/crm/disparos/{did2}/cancelar", headers=h, timeout=30).status_code == 200
        assert db.office_crm_disparos.find_one({"disparo_id": did2})["status"] == "cancelado"
        assert requests.post(f"{API}/office/crm/disparos/{did2}/cancelar", headers=h, timeout=30).status_code == 404
        assert requests.post(f"{API}/office/crm/disparos/{did}/cancelar", headers=_h(E["mtok"]), timeout=30).status_code == 403
