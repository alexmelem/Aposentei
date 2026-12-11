# Iter244: reteste das correções do iter243 (WhatsApp 424 sem gravar, GET com erro, ativar idempotente, renovação paralela, equipe, area_invalida, estorno IA)
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import base64
import jwt
import pytest
import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OWNER_OFFICE = "of_a9afc3c07a08"
PH1, PH2, PH3 = "5511900011111", "5511900022222", "5511900033333"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _saldo(oid):
    return sum(g["quantidade"] for g in db.credit_grants.find({"office_id": oid, "ativo": True}, {"quantidade": 1}))


def _hook(oid, seg, phone, mid, text="oi", sender=None):
    b = {"type": "ReceivedCallback", "phone": phone, "messageId": mid, "fromMe": False, "momment": int(time.time() * 1000), "text": {"message": text}}
    if sender:
        b["senderName"] = sender
    return requests.post(f"{API}/whatsapp/entrada/{oid}/{seg}", json=b, timeout=30)


@pytest.fixture(scope="module")
def S():
    uid = f"user_TEST_fx{uuid.uuid4().hex[:6]}"
    mid_uid = f"user_TEST_fm{uuid.uuid4().hex[:6]}"
    nc_uid = f"user_TEST_fn{uuid.uuid4().hex[:6]}"
    t = datetime.now(timezone.utc)
    for u in (uid, mid_uid):
        db.users.insert_one({"user_id": u, "email": f"{u.lower()}@exemplo.com", "name": "TEST_FIX", "role": "patient", "created_at": t,
                             "ia_consent_at": t, "ia_consent_versao": "ia-v1-2026-12"})
    tok = _tok(uid)
    r = requests.post(f"{API}/offices", headers=_h(tok), json={"name": "TEST_FIX iter244", "kind": "escritorio"}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    db.office_members.insert_one({"office_id": oid, "user_id": mid_uid, "email": f"{mid_uid.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": t})
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 20, "bonus": 0, "quantidade": 20,
                                 "valor_pago": 0.0, "origem": "TEST_iter244", "ativo": True, "expira_em": None, "paid_at": t, "at": t})
    d = {"uid": uid, "tok": tok, "oid": oid, "mem": mid_uid, "mtok": _tok(mid_uid), "nc": nc_uid, "gid": gid, "seg": f"TESTseg{uuid.uuid4().hex[:8]}"}
    owner_wa_before = (db.offices.find_one({"office_id": OWNER_OFFICE}, {"_id": 0, "wa": 1}) or {}).get("wa")
    d["owner_wa_before"] = owner_wa_before
    yield d
    db.office_members.delete_many({"office_id": oid, "user_id": nc_uid})
    cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
    db.office_clients.delete_many({"office_id": oid})
    db.office_crm_contatos.delete_many({"office_id": oid})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.office_crm_tarefas.delete_many({"office_id": oid})
    db.office_crm_cobrancas.delete_many({"office_id": oid})
    db.office_wa_msgs.delete_many({"office_id": oid})
    db.office_wa_conversas.delete_many({"office_id": oid})
    db.credit_grants.delete_one({"grant_id": gid})
    db.office_members.delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid})
    db.users.delete_many({"user_id": {"$in": [uid, mid_uid, nc_uid]}})


class TestCobrancaFix:
    # (3) ativar com CRM ativo não cobra de novo
    def test_ativar_idempotente(self, S):
        h = _h(S["tok"])
        r1 = requests.post(f"{API}/office/crm/ativar", headers=h, timeout=30)
        assert r1.status_code == 200, r1.text
        s1 = _saldo(S["oid"])
        assert s1 == 18
        r2 = requests.post(f"{API}/office/crm/ativar", headers=h, timeout=30)
        assert r2.status_code == 200 and r2.json()["ativo"] is True and r2.json()["ate"][:23] == r1.json()["ate"][:23], (r1.text, r2.text)
        assert _saldo(S["oid"]) == s1
        assert db.office_crm_cobrancas.count_documents({"office_id": S["oid"]}) == 1

    # (4) renovação automática paralela sem 402
    def test_renovacao_paralela(self, S):
        for rodada in range(2):
            # rodada 2: limpa a trava da rodada 1 (ela não é liberada depois da renovação; ver test_trava_nao_liberada)
            db.offices.update_one({"office_id": S["oid"]}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) - timedelta(hours=1), "crm_renovar": True, "crm_renovando": None}})
            before = _saldo(S["oid"])
            with ThreadPoolExecutor(8) as ex:
                codes = list(ex.map(lambda _: requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).status_code, range(8)))
            print("rodada", rodada, "codes:", codes)
            assert _saldo(S["oid"]) == before - 2
            assert all(c == 200 for c in codes), codes

    # trava crm_renovando fica gravada após renovar: nova expiração em menos de 1 min devolve 402 mesmo com saldo
    def test_trava_nao_liberada(self, S):
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) - timedelta(hours=1), "crm_renovar": True}})
        r = requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30)
        ok = r.status_code
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) + timedelta(days=30), "crm_renovando": None}})
        assert ok == 200, f"renovação logo depois de outra (trava não liberada): {ok} {r.text}"

    # (6) área fora da lista do perfil
    def test_area_invalida(self, S):
        h = _h(S["tok"])
        r = requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": "TEST_area", "area": "TEST_Astronomia"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "area_invalida", r.text
        areas = requests.get(f"{API}/office/crm/funil", headers=h, timeout=30).json()["modelo"]["areas"]
        r = requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": "TEST_area ok", "area": areas[0]}, timeout=30)
        assert r.status_code == 200, r.text
        r = requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": "TEST_area vazia", "area": ""}, timeout=30)
        assert r.status_code == 200, r.text


class TestWhatsAppFix:
    # (1) PUT inválido -> 424 e não grava
    def test_put_invalido_424_nao_grava(self, S):
        h = _h(S["tok"])
        r = requests.put(f"{API}/office/whatsapp", headers=h, json={"instance_id": "TESTINSTANCE123", "instance_token": "TESTTOKEN12345", "client_token": ""}, timeout=60)
        assert r.status_code == 424 and r.json()["detail"] == "whatsapp_indisponivel", (r.status_code, r.text[:300])
        assert (db.offices.find_one({"office_id": S["oid"]}, {"wa": 1}) or {}).get("wa") in (None, {})
        g = requests.get(f"{API}/office/whatsapp", headers=h, timeout=60)
        assert g.status_code == 200 and g.json()["configurado"] is False and g.json()["pode_configurar"] is True, g.text

    # (1) GET com credenciais gravadas que falham -> 200 erro:true
    def test_get_credenciais_falhas(self, S):
        oid = S["oid"]
        key = base64.b64decode(os.environ["PROTOCOL_VAULT_KEY"])
        n = os.urandom(12)
        db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"instance_id": "TESTINSTBAD", "nonce": n, "ct": AESGCM(key).encrypt(n, b"TESTBADTOKEN", oid.encode()),
                                                                     "segredo": S["seg"]}}})
        g = requests.get(f"{API}/office/whatsapp", headers=_h(S["tok"]), timeout=60)
        assert g.status_code == 200, g.text
        d = g.json()
        assert d["configurado"] is True and d.get("erro") is True and d["conectado"] is False and d["pode_configurar"] is True, d
        gm = requests.get(f"{API}/office/whatsapp", headers=_h(S["mtok"]), timeout=60)
        assert gm.status_code == 200 and gm.json()["pode_configurar"] is False, gm.text

    # (2) enviar com credenciais que falham -> 424 (não 502)
    def test_enviar_424(self, S):
        assert _hook(S["oid"], S["seg"], PH1, "TESTf1", "Olá, quero aposentar", sender="TEST Contato Um").status_code == 200
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/enviar", headers=_h(S["tok"]), json={"texto": "TEST resposta"}, timeout=60)
        assert r.status_code == 424 and r.json()["detail"] == "whatsapp_indisponivel", (r.status_code, r.text[:300])

    # (5) equipe só vê conversas sem cadastro ou dos clientes dela
    def test_equipe_conversas(self, S):
        h, hm = _h(S["tok"]), _h(S["mtok"])
        assert _hook(S["oid"], S["seg"], PH2, "TESTf2", "Sou cliente do dono", sender="TEST Dois").status_code == 200
        assert _hook(S["oid"], S["seg"], PH3, "TESTf3", "Sou cliente do membro", sender="TEST Tres").status_code == 200
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH2}/cadastrar", headers=h, json={"name": "TEST Cliente Dono"}, timeout=30)
        assert r.status_code == 200, r.text
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH3}/cadastrar", headers=hm, json={"name": "TEST Cliente Membro"}, timeout=30)
        assert r.status_code == 200, r.text
        lst = requests.get(f"{API}/office/whatsapp/conversas", headers=hm, timeout=30).json()
        phones = {c["phone"] for c in lst}
        assert phones == {PH1, PH3}, phones
        assert next(c for c in lst if c["phone"] == PH3)["cliente_nome"] == "TEST Cliente Membro"
        assert requests.get(f"{API}/office/whatsapp/conversas/{PH2}", headers=hm, timeout=30).status_code == 404
        assert requests.post(f"{API}/office/whatsapp/conversas/{PH2}/sugerir", headers=hm, timeout=30).status_code == 404
        assert requests.post(f"{API}/office/whatsapp/conversas/{PH2}/enviar", headers=hm, json={"texto": "x"}, timeout=30).status_code == 404
        d = requests.get(f"{API}/office/whatsapp/conversas/{PH3}", headers=hm, timeout=30)
        assert d.status_code == 200 and d.json()["conversa"]["cliente_nome"] == "TEST Cliente Membro"
        assert requests.get(f"{API}/office/whatsapp/conversas/{PH1}", headers=hm, timeout=30).status_code == 200
        own = {c["phone"] for c in requests.get(f"{API}/office/whatsapp/conversas", headers=h, timeout=30).json()}
        assert own == {PH1, PH2, PH3}

    # (7) 428 consentimento_ia dentro da rota devolve o crédito (token por ?token= passa pelo middleware)
    def test_sugerir_428_estorna(self, S):
        db.users.update_one({"user_id": S["mem"]}, {"$unset": {"ia_consent_at": "", "ia_consent_versao": ""}})
        try:
            before = _saldo(S["oid"])
            r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/sugerir", headers=_h(S["mtok"]), timeout=60)
            assert r.status_code == 428 and r.json()["detail"] == "consentimento_ia", r.text
            r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/sugerir?token={S['mtok']}", timeout=60)
            print("via ?token=:", r.status_code, r.text[:120])
            assert r.status_code == 428, (r.status_code, r.text[:200])
            assert _saldo(S["oid"]) == before, f"crédito não devolvido: {before} -> {_saldo(S['oid'])}"
        finally:
            t = datetime.now(timezone.utc)
            db.users.update_one({"user_id": S["mem"]}, {"$set": {"ia_consent_at": t, "ia_consent_versao": "ia-v1-2026-12"}})

    # sugerir real pelo dono: debita 1 e devolve dados válidos
    def test_sugerir_ok(self, S):
        before = _saldo(S["oid"])
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/sugerir", headers=_h(S["tok"]), timeout=120)
        assert r.status_code == 200, r.text
        assert r.json()["creditos"] == 1 and _saldo(S["oid"]) == before - 1

    def test_owner_office_intacto(self, S):
        w = (db.offices.find_one({"office_id": OWNER_OFFICE}, {"_id": 0, "wa": 1}) or {}).get("wa")
        assert w == S["owner_wa_before"], w
        assert w.get("segredo") == "segtest123" and w.get("instance_id") == "x"
