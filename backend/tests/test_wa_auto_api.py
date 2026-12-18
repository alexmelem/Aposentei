# WhatsApp do espaço (servidor próprio /api/zap): estado/conectar, resposta automática (GET/PUT /office/whatsapp/auto) e webhook Evolution.
# Usa os escritórios TEST_ de /tmp/iter375.json (python tests/ui_setup_iter375.py setup). Nada é enviado a números reais.
import json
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
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter375.json"))
OWNER = ST["contabil"]
OID = OWNER["office_id"]
FONE = "5511900000" + str(int(time.time()) % 1000).zfill(3)  # número fictício


def H(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module", autouse=True)
def setup_module_data():
    db.offices.update_one({"office_id": OID}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) + timedelta(days=2)}})
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_wamem{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_wa membro", "role": "patient", "created_at": now,
                         "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    db.office_members.insert_one({"office_id": OID, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "contabil", "status": "ativo", "created_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(hours=3)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    pytest.member_tok = tok
    yield
    db.office_members.delete_one({"office_id": OID, "user_id": uid})
    db.users.delete_one({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
    for c in ("office_wa_msgs", "office_wa_conversas", "office_crm_contatos"):
        db[c].delete_many({"office_id": OID})
    db.doc_pedidos.delete_many({"office_id": OID, "por": "auto"})
    db.offices.update_one({"office_id": OID}, {"$unset": {"wa": "", "wa_auto": "", "crm_teste_ate": ""}})


# --- diagnóstico: servidor indisponível → GET responde, PUT devolve 424
class TestConexao:
    def test_estado_sem_instancia(self):
        r = requests.get(f"{BASE_URL}/api/office/whatsapp", headers=H(OWNER["token"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["configurado"] is False and d["conectado"] is False and d["servico_ok"] is True and d["pode_configurar"] is True

    def test_conectar_424_quando_servidor_fora(self):
        r = requests.put(f"{BASE_URL}/api/office/whatsapp", headers=H(OWNER["token"]), json={}, timeout=60)
        assert r.status_code == 424, r.text
        assert r.json()["detail"] == "whatsapp_indisponivel"
        assert not (db.offices.find_one({"office_id": OID}, {"wa": 1}) or {}).get("wa")
        r2 = requests.get(f"{BASE_URL}/api/office/whatsapp", headers=H(OWNER["token"]), timeout=30)
        assert r2.status_code == 200 and r2.json()["configurado"] is False

    def test_conectar_membro_403(self):
        r = requests.put(f"{BASE_URL}/api/office/whatsapp", headers=H(pytest.member_tok), json={}, timeout=30)
        assert r.status_code == 403, r.text


# --- resposta automática: leitura/gravação/validações/permissão
class TestAuto:
    def test_padrao_desligado(self):
        r = requests.get(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ativo"] is False and d["dias"] == [0, 1, 2, 3, 4] and d["inicio"] == "08:00" and d["fim"] == "18:00"
        assert d["pode"] is True and isinstance(d["docs_opcoes"], list) and len(d["docs_opcoes"]) > 0
        assert d["horario_txt"] == "seg a sex, das 08:00 às 18:00"

    def test_gravar_e_persistir(self):
        body = {"ativo": True, "dias": [5, 0, 1, 1, 9], "inicio": "09:00", "fim": "17:30", "intervalo_h": 6, "msg_fora": "TEST_ Olá {nome}, fora do horário {horario}",
                "enviar_horario": True, "enviar_docs": True, "docs_kinds": ["rg"], "link_extra": "https://exemplo.com/x", "boas_vindas_ativo": True,
                "msg_boas_vindas": "TEST_ bem-vindo", "palavras": [{"palavra": "preço", "resposta": "TEST_ tabela {link}"}]}
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), json=body, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["dias"] == [0, 1, 5]
        g = requests.get(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), timeout=30).json()
        assert g["ativo"] is True and g["inicio"] == "09:00" and g["fim"] == "17:30" and g["intervalo_h"] == 6
        assert g["palavras"][0]["palavra"] == "preço" and g["link_extra"] == "https://exemplo.com/x" and g["docs_kinds"] == ["rg"]
        assert g["horario_txt"] == "seg, ter, sáb, das 09:00 às 17:30"

    def test_inicio_depois_do_fim_wa11(self):
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), json={"inicio": "18:00", "fim": "08:00"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "WA-11"

    def test_link_invalido_wa12(self):
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), json={"link_extra": "ftp://x.com"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "WA-12"

    def test_link_http_rejeitado(self):  # o texto do erro pede https://
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), json={"link_extra": "http://x.com"}, timeout=30)
        assert r.status_code == 422, f"http:// aceito: {r.status_code}"

    def test_onze_palavras_422(self):
        p = [{"palavra": f"pal{i}", "resposta": "resp"} for i in range(11)]
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(OWNER["token"]), json={"palavras": p}, timeout=30)
        assert r.status_code == 422

    def test_membro_403_e_le(self):
        r = requests.put(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(pytest.member_tok), json={"ativo": False}, timeout=30)
        assert r.status_code == 403, r.text
        g = requests.get(f"{BASE_URL}/api/office/whatsapp/auto", headers=H(pytest.member_tok), timeout=30)
        assert g.status_code == 200 and g.json()["pode"] is False

    def test_sem_token_401(self):
        r = requests.get(f"{BASE_URL}/api/office/whatsapp/auto", timeout=30)
        assert r.status_code in (401, 403)


# --- webhook Evolution (instância plantada no banco; o envio de resposta falha no servidor fora do ar e não quebra)
class TestWebhook:
    def test_entrada_grava_msg_e_conversa(self):
        seg = uuid.uuid4().hex
        db.offices.update_one({"office_id": OID}, {"$set": {"wa": {"instance": "t-TEST_inexistente", "segredo": seg}}})
        db.offices.update_one({"office_id": OID}, {"$set": {"wa_auto.ativo": True, "wa_auto.dias": []}})  # sempre fora do horário
        mid = "TEST_" + uuid.uuid4().hex[:10]
        p = {"event": "messages.upsert", "data": {"key": {"remoteJid": f"{FONE}@s.whatsapp.net", "fromMe": False, "id": mid}, "pushName": "TEST_ Fulano",
                                                  "message": {"conversation": "oi, tudo bem?"}, "messageTimestamp": int(time.time())}}
        r = requests.post(f"{BASE_URL}/api/whatsapp/entrada/{OID}/{seg}", json=p, timeout=60)
        assert r.status_code == 200 and r.json() == {"ok": True}
        m = db.office_wa_msgs.find_one({"office_id": OID, "msg_id": mid})
        assert m and m["phone"] == FONE and m["texto"] == "oi, tudo bem?" and m["de_mim"] is False
        cv = db.office_wa_conversas.find_one({"office_id": OID, "phone": FONE})
        assert cv and cv["nome"] == "TEST_ Fulano" and cv["nao_lidas"] == 1 and cv["ultima"] == "oi, tudo bem?"
        pytest.wa_cv_auto = cv.get("auto")
        # duplicado não regrava
        r = requests.post(f"{BASE_URL}/api/whatsapp/entrada/{OID}/{seg}", json=p, timeout=60)
        assert r.status_code == 200 and db.office_wa_msgs.count_documents({"office_id": OID, "msg_id": mid}) == 1
        # segredo errado
        assert requests.post(f"{BASE_URL}/api/whatsapp/entrada/{OID}/errado", json=p, timeout=30).status_code == 404

    def test_estado_com_instancia_servidor_fora(self):
        r = requests.get(f"{BASE_URL}/api/office/whatsapp", headers=H(OWNER["token"]), timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["configurado"] is True and d["conectado"] is False and d.get("erro") is True
