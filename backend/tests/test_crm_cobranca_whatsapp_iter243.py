# Iter243: cobrança mensal do CRM (2 créditos) + WhatsApp do espaço (webhook Z-API, caixa, sugestão IA, cadastro pela conversa)
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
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
OWNER_OFFICE = "of_a9afc3c07a08"
OWNER_UID = "user_b97dfe64915f"
PH1, PH2, PHG = "5511900001111", "5511900002222", "5511900003333"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _saldo(oid):
    return sum(g["quantidade"] for g in db.credit_grants.find({"office_id": oid, "ativo": True}, {"quantidade": 1}))


def _grant(S, n):
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    t = datetime.now(timezone.utc)
    db.credit_grants.insert_one({"grant_id": gid, "office_id": S["oid"], "tipo": "pacote", "prioridade": 2, "concedido": n, "bonus": 0, "quantidade": n,
                                 "valor_pago": 0.0, "origem": "TEST_iter243", "ativo": True, "expira_em": None, "paid_at": t, "at": t})
    S["grants"].append(gid)


def _hook(oid, seg, phone, mid, text="oi", sender=None, **kw):
    b = {"type": "ReceivedCallback", "phone": phone, "messageId": mid, "fromMe": False, "momment": int(time.time() * 1000), "text": {"message": text}, **kw}
    if sender:
        b["senderName"] = sender
    return requests.post(f"{API}/whatsapp/entrada/{oid}/{seg}", json=b, timeout=30)


@pytest.fixture(scope="module")
def S():
    uid = f"user_TEST_crm{uuid.uuid4().hex[:6]}"
    mid_uid = f"user_TEST_mem{uuid.uuid4().hex[:6]}"
    t = datetime.now(timezone.utc)
    for u in (uid, mid_uid):
        db.users.insert_one({"user_id": u, "email": f"{u.lower()}@exemplo.com", "name": "TEST_CRM", "role": "patient", "created_at": t,
                             "ia_consent_at": t, "ia_consent_versao": "ia-v1-2026-12"})
    tok = _tok(uid)
    r = requests.post(f"{API}/offices", headers=_h(tok), json={"name": "TEST_CRM Cobranca", "kind": "escritorio"}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    db.office_members.insert_one({"office_id": oid, "user_id": mid_uid, "email": f"{mid_uid.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": t})
    d = {"uid": uid, "tok": tok, "oid": oid, "mem": mid_uid, "mtok": _tok(mid_uid), "grants": [], "seg": f"TESTseg{uuid.uuid4().hex[:8]}"}
    yield d
    cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
    db.office_clients.delete_many({"office_id": oid})
    db.office_crm_contatos.delete_many({"office_id": oid})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.office_crm_tarefas.delete_many({"office_id": oid})
    db.office_crm_cobrancas.delete_many({"office_id": oid})
    db.office_wa_msgs.delete_many({"office_id": oid})
    db.office_wa_conversas.delete_many({"office_id": oid})
    db.credit_grants.delete_many({"grant_id": {"$in": d["grants"]}})
    db.office_members.delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid})
    db.users.delete_many({"user_id": {"$in": [uid, mid_uid]}})


class TestCobranca:
    def test_estado_inativo(self, S):
        r = requests.get(f"{API}/office/crm/estado", headers=_h(S["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ativo"] is False and d["custo"] == 2 and d["saldo"] == 0 and d["pode"] is True and d["isento"] is False and d["ate"] is None

    def test_rotas_bloqueadas_402(self, S):
        h = _h(S["tok"])
        reqs = [("get", "/office/crm/funil", None), ("get", "/office/crm/tarefas", None), ("post", "/office/crm/clientes", {"name": "TEST_x"}),
                ("get", "/office/whatsapp", None), ("get", "/office/whatsapp/conversas", None)]
        for m, p, b in reqs:
            r = getattr(requests, m)(f"{API}{p}", headers=h, json=b, timeout=30)
            assert r.status_code == 402 and r.json()["detail"] == "crm_inativo", (p, r.status_code, r.text)

    def test_ativar_sem_saldo(self, S):
        r = requests.post(f"{API}/office/crm/ativar", headers=_h(S["tok"]), timeout=30)
        assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente", r.text

    def test_membro_nao_ativa(self, S):
        r = requests.post(f"{API}/office/crm/ativar", headers=_h(S["mtok"]), timeout=30)
        assert r.status_code == 403, r.text
        r = requests.post(f"{API}/office/crm/renovacao", headers=_h(S["mtok"]), json={"renovar": False}, timeout=30)
        assert r.status_code == 403, r.text
        assert requests.get(f"{API}/office/crm/estado", headers=_h(S["mtok"]), timeout=30).json()["pode"] is False

    def test_ativar_debita_2(self, S):
        _grant(S, 10)
        r = requests.post(f"{API}/office/crm/ativar", headers=_h(S["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        ate = datetime.fromisoformat(r.json()["ate"])
        assert timedelta(days=29, hours=23) < ate - datetime.now(timezone.utc) <= timedelta(days=30)
        e = requests.get(f"{API}/office/crm/estado", headers=_h(S["tok"]), timeout=30).json()
        assert e["ativo"] is True and e["saldo"] == 8 and e["renovar"] is True
        assert requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).status_code == 200

    def test_renovacao_toggle(self, S):
        h = _h(S["tok"])
        assert requests.post(f"{API}/office/crm/renovacao", headers=h, json={"renovar": False}, timeout=30).status_code == 200
        assert requests.get(f"{API}/office/crm/estado", headers=h, timeout=30).json()["renovar"] is False
        # vencido + renovar desligado: bloqueia e não cobra
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) - timedelta(hours=1)}})
        r = requests.get(f"{API}/office/crm/funil", headers=h, timeout=30)
        assert r.status_code == 402 and _saldo(S["oid"]) == 8
        assert requests.post(f"{API}/office/crm/renovacao", headers=h, json={"renovar": True}, timeout=30).status_code == 200

    def test_renovacao_automatica_paralela(self, S):
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) - timedelta(hours=1), "crm_renovar": True}})
        before = _saldo(S["oid"])
        with ThreadPoolExecutor(6) as ex:
            codes = list(ex.map(lambda _: requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).status_code, range(6)))
        print("codes paralelos:", codes)
        assert _saldo(S["oid"]) == before - 2, f"debitado {before - _saldo(S['oid'])}"
        assert requests.get(f"{API}/office/crm/estado", headers=_h(S["tok"]), timeout=30).json()["ativo"] is True
        assert 200 in codes
        S["codes_paralelos"] = codes

    def test_renovacao_paralela_sem_402(self, S):
        codes = S.get("codes_paralelos") or []
        assert all(c == 200 for c in codes), f"requisições concorrentes durante a renovação recebem 402: {codes}"


class TestWhatsApp:
    def test_estado_nao_configurado(self, S):
        r = requests.get(f"{API}/office/whatsapp", headers=_h(S["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json() == {"configurado": False, "conectado": False, "qr": None, "pode_configurar": True}

    def test_conectar_dados_falsos_424(self, S):
        h = _h(S["tok"])
        r = requests.put(f"{API}/office/whatsapp", headers=h, json={"instance_id": "TESTINSTANCE123", "instance_token": "TESTTOKEN12345", "client_token": ""}, timeout=60)
        assert r.status_code == 424 and r.json()["detail"] == "whatsapp_indisponivel", r.text

    def test_estado_apos_conexao_falha(self, S):
        r = requests.get(f"{API}/office/whatsapp", headers=_h(S["tok"]), timeout=60)
        # após PUT falho as credenciais falsas ficam gravadas; a aba deveria voltar ao formulário, não quebrar
        ok = r.status_code == 200
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"wa": {"segredo": S["seg"], "instance_id": "x"}}})
        assert ok, f"GET /office/whatsapp depois de PUT com dados falsos: {r.status_code} {r.text}"

    def test_webhook_segredo_errado(self, S):
        db.offices.update_one({"office_id": S["oid"]}, {"$set": {"wa": {"segredo": S["seg"], "instance_id": "x"}}})
        assert _hook(S["oid"], "errado", PH1, "TESTm0").status_code == 404

    def test_webhook_cria_dedup_grupo_nome(self, S):
        seg = S["seg"]
        assert _hook(S["oid"], seg, PH1, "TESTm1", "Olá, quero me aposentar", sender="TEST João Lima").status_code == 200
        assert _hook(S["oid"], seg, PH1, "TESTm1", "Olá, quero me aposentar", sender="TEST João Lima").status_code == 200  # duplicada
        assert _hook(S["oid"], seg, PH1, "TESTm2", "Trabalhei 30 anos em fábrica com ruído").status_code == 200  # sem senderName
        assert _hook(S["oid"], seg, PHG, "TESTg1", "grupo", sender="G", isGroup=True).status_code == 200
        assert db.office_wa_msgs.count_documents({"office_id": S["oid"], "phone": PH1}) == 2
        assert db.office_wa_conversas.count_documents({"office_id": S["oid"], "phone": PHG}) == 0
        cv = db.office_wa_conversas.find_one({"office_id": S["oid"], "phone": PH1})
        assert cv["nome"] == "TEST João Lima" and cv["nao_lidas"] == 2 and cv["client_id"] is None

    def test_lista_e_abre_zera(self, S):
        h = _h(S["tok"])
        lst = requests.get(f"{API}/office/whatsapp/conversas", headers=h, timeout=30).json()
        c = next(x for x in lst if x["phone"] == PH1)
        assert c["nao_lidas"] == 2 and c["ultima"].startswith("Trabalhei")
        r = requests.get(f"{API}/office/whatsapp/conversas/{PH1}", headers=h, timeout=30)
        assert r.status_code == 200 and [m["texto"][:3] for m in r.json()["mensagens"]] == ["Olá", "Tra"]
        assert db.office_wa_conversas.find_one({"office_id": S["oid"], "phone": PH1})["nao_lidas"] == 0
        assert requests.get(f"{API}/office/whatsapp/conversas/5500000000000", headers=h, timeout=30).status_code == 404

    def test_sugerir_ia_debita_1(self, S):
        h = _h(S["tok"])
        before = _saldo(S["oid"])
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/sugerir", headers=h, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        f = requests.get(f"{API}/office/crm/funil", headers=h, timeout=30).json()
        print("sugestao:", d)
        assert d["area"] in f["modelo"]["areas"] and d["etapa"] in [e["key"] for e in f["etapas"]]
        assert isinstance(d["resumo"], str) and len(d["resumo"]) > 10 and d["creditos"] == 1
        assert _saldo(S["oid"]) == before - 1

    def test_cadastrar_novo_e_historico(self, S):
        h = _h(S["tok"])
        assert requests.post(f"{API}/office/whatsapp/conversas/{PH1}/cadastrar", headers=h, json={"name": "J"}, timeout=30).status_code == 422
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH1}/cadastrar", headers=h,
                          json={"name": "TEST João Lima", "area": "Previdenciário", "etapa": "triagem", "resumo": "TEST quer aposentadoria especial"}, timeout=30)
        assert r.status_code == 200, r.text
        cid = r.json()["client_id"]
        S["cid"] = cid
        c = requests.get(f"{API}/office/crm/clientes/{cid}", headers=h, timeout=30).json()
        cli = c.get("cliente") or c
        assert cli["whatsapp"] == PH1 and cli["name"] == "TEST João Lima"
        hist = db.office_crm_contatos.find_one({"office_id": S["oid"], "client_id": cid, "tipo": "whatsapp"})
        assert hist and "Resumo: TEST quer" in hist["texto"] and "Trabalhei 30 anos" in hist["texto"]
        assert _hook(S["oid"], S["seg"], PH1, "TESTm3", "Mandei a CTPS").status_code == 200
        assert db.office_crm_contatos.find_one({"office_id": S["oid"], "client_id": cid, "texto": "Mensagem recebida: Mandei a CTPS"})
        lst = requests.get(f"{API}/office/whatsapp/conversas", headers=h, timeout=30).json()
        assert next(x for x in lst if x["phone"] == PH1)["cliente_nome"] == "TEST João Lima"

    def test_vincular_existente(self, S):
        h = _h(S["tok"])
        assert _hook(S["oid"], S["seg"], PH2, "TESTn1", "Sou a esposa do João", sender="TEST Ana").status_code == 200
        assert requests.post(f"{API}/office/whatsapp/conversas/{PH2}/cadastrar", headers=h, json={"client_id": "oc_naoexiste"}, timeout=30).status_code == 404
        r = requests.post(f"{API}/office/whatsapp/conversas/{PH2}/cadastrar", headers=h, json={"client_id": S["cid"]}, timeout=30)
        assert r.status_code == 200 and r.json()["client_id"] == S["cid"]
        assert db.office_wa_conversas.find_one({"office_id": S["oid"], "phone": PH2})["client_id"] == S["cid"]
        assert db.office_clients.count_documents({"office_id": S["oid"]}) == 1

    def test_isolamento(self, S):
        ho = _h(_tok(OWNER_UID))
        assert requests.get(f"{API}/office/whatsapp/conversas/{PH1}", headers=ho, timeout=30).status_code == 404
        assert all(c["phone"] not in (PH1, PH2) for c in requests.get(f"{API}/office/whatsapp/conversas", headers=ho, timeout=30).json())
        assert requests.post(f"{API}/office/whatsapp/conversas/{PH2}/cadastrar", headers=_h(S["tok"]), json={"client_id": "oc_ee8686e13d53"}, timeout=30).status_code == 404

    def test_owner_office_ativo(self, S):
        e = requests.get(f"{API}/office/crm/estado", headers=_h(_tok(OWNER_UID)), timeout=30).json()
        assert e["ativo"] is True and e["custo"] == 2
