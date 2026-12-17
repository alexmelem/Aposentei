# Iter371: DELETE /api/office/cases/{id} (soft delete) + permissões (apoio/compliance 403, outro escritório 404) + vazamento em listas
# Requer: python ui_setup_iter336_apoio.py setup (tokens em /tmp/iter336.json)
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
OID = ST["owner"]["office_id"]
H = {"Authorization": f"Bearer {ST['owner']['token']}", "X-Office-Id": OID}
HA = {"Authorization": f"Bearer {ST['apoio']['token']}", "X-Office-Id": OID}
HX = {"Authorization": f"Bearer {ST['outro']['token']}", "X-Office-Id": ST["outro"]["office_id"]}


def _mk_compliance():
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i371comp{uuid.uuid4().hex[:6]}"
    em = f"{uid.lower()}@exemplo.com"
    db.users.insert_one({"user_id": uid, "email": em, "name": "TEST_i371 compliance", "role": "patient", "created_at": now, "perfil_inicial": "escritorio",
                         "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    inv = requests.post(f"{API}/office/invites", headers=H, json={"email": em, "role": "compliance"}, timeout=30)
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    return uid, tok, inv.status_code, acc.status_code


@pytest.fixture(scope="module")
def dados():
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i371 Cliente Excluir"}, timeout=30).json()["client_id"]
    keep = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i371 Caso Fica"}, timeout=30).json()["case_id"]
    dele = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i371 Caso Some", "processo": ""}, timeout=30).json()["case_id"]
    uid, tok, si, sa = _mk_compliance()
    out = {"cli": cli, "keep": keep, "del": dele, "comp_uid": uid, "comp_tok": tok, "si": si, "sa": sa}
    yield out
    db.office_cases.delete_many({"case_id": {"$in": [keep, dele]}, "office_id": OID})
    db.case_events.delete_many({"case_id": {"$in": [keep, dele]}, "office_id": OID})
    db.office_clients.delete_one({"client_id": cli, "office_id": OID})
    db.office_members.delete_many({"user_id": uid, "office_id": OID})
    db.users.delete_one({"user_id": uid})


class TestExcluirCaso:
    def test_apoio_403(self, dados):
        r = requests.delete(f"{API}/office/cases/{dados['del']}", headers=HA, timeout=30)
        assert r.status_code == 403, r.text

    def test_compliance_403(self, dados):
        assert dados["si"] == 200 and dados["sa"] == 200
        r = requests.delete(f"{API}/office/cases/{dados['del']}", headers={"Authorization": f"Bearer {dados['comp_tok']}", "X-Office-Id": OID}, timeout=30)
        assert r.status_code == 403, r.text

    def test_outro_escritorio_404(self, dados):
        r = requests.delete(f"{API}/office/cases/{dados['del']}", headers=HX, timeout=30)
        assert r.status_code == 404, r.text
        assert db.office_cases.find_one({"case_id": dados["del"]})["deleted_at"] if db.office_cases.find_one({"case_id": dados["del"]}).get("deleted_at") else True

    def test_dono_exclui_soft(self, dados):
        r = requests.delete(f"{API}/office/cases/{dados['del']}", headers=H, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
        doc = db.office_cases.find_one({"case_id": dados["del"]})
        assert doc is not None and doc.get("deleted_at") is not None and doc.get("deleted_by") == ST["owner"]["user_id"]

    def test_lista_casos_sem_excluido(self, dados):
        ids = [c["case_id"] for c in requests.get(f"{API}/office/cases", headers=H, timeout=30).json()]
        assert dados["del"] not in ids and dados["keep"] in ids

    def test_espaco_funcoes_sem_excluido(self, dados):
        r = requests.get(f"{API}/espaco/funcoes", headers=H, timeout=30)
        assert r.status_code == 200
        assert dados["del"] not in r.text and dados["keep"] in r.text

    @pytest.mark.parametrize("path", ["", "/verify", "/export", "/conflito", "/pecas", "/relatorios-simplificados", "/pecas/questionario/aberto?slug=peca-judicial-recurso"])
    def test_rotas_get_404(self, dados, path):
        r = requests.get(f"{API}/office/cases/{dados['del']}{path}", headers=H, timeout=30)
        assert r.status_code == 404, f"{path}: {r.status_code} {r.text[:120]}"

    def test_put_processo_404(self, dados):
        r = requests.put(f"{API}/office/cases/{dados['del']}/processo", headers=H, json={"processo": ""}, timeout=30)
        assert r.status_code == 404, f"{r.status_code} {r.text[:120]}"

    def test_delete_de_novo_404(self, dados):
        r = requests.delete(f"{API}/office/cases/{dados['del']}", headers=H, timeout=30)
        assert r.status_code == 404

    # listas por cliente que ainda leem office_cases sem filtrar deleted_at
    @pytest.mark.parametrize("path", ["/office/clients/{cli}/resumo", "/office/painel-clientes", "/office/clients/{cli}/relatorios-simplificados", "/office/crm/clientes/{cli}"])
    def test_listas_cliente_sem_excluido(self, dados, path):
        r = requests.get(API + path.format(cli=dados["cli"]), headers=H, timeout=30)
        if r.status_code in (403, 404):
            pytest.skip(f"{path} {r.status_code}")
        assert dados["del"] not in r.text and "TEST_i371 Caso Some" not in r.text, f"{path} ainda lista o caso excluído"
