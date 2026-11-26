# Iter 80: Plano Jurídico — envio de documentos pelo chat (cliente), pasta do cliente (advogado), petição IA com conversa+documentos
import io
import os
import re
import time
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
BASE = (os.environ.get('EXPO_BACKEND_URL') or _fe).rstrip('/')
B = BASE + "/api"
FACT = "TEST_ trabalhei como pedreiro na Construtora Alfaville de 2005 a 2019 e caí do andaime em março de 2019, fraturando a coluna lombar"


def _login(e, p):
    r = requests.post(f"{B}/auth/login", json={"email": e, "password": p})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(b, "PNG")
    return b.getvalue()


def _pdf():
    return (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
            b"3 0 obj<</Type/Page/MediaBox[0 0 200 200]/Parent 2 0 R>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")


@pytest.fixture(scope="module")
def ctx():
    t = uuid.uuid4().hex[:6]
    email = f"test_it80_{t}@example.com"
    p = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"TEST80{t} Cliente", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735", "private_app_ack_at": now, "terms_ack_at": now, "legal_terms_at": now}})
    db.adhesions.insert_one({"adhesion_id": f"adh_it80{t}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": now, "installments": 12, "accepted": True, "price": 0})
    adm = _login("equipe@inssfacil.com", "EquipeINSS2026")
    assert requests.post(f"{B}/admin/clients/{uid}/legal-lawyer", json={"lawyer_id": "lw_carlos_mendes"}, headers=adm).status_code == 200
    d = {"uid": uid, "email": email, "first": f"TEST80{t}", "cli": {"Authorization": f"Bearer {p['session_token']}"}, "adm": adm,
         "lw": _login("advogado@aposentei.com", "Advogado2026")}
    yield d
    for c in ("adhesions", "legal_messages", "legal_meetings", "support_messages", "notifications", "user_sessions", "documents", "triages", "legal_folder_links", "drive_analyses"):
        db[c].delete_many({"user_id": uid})
    db.legal_folder_links.delete_many({"client_id": uid})
    db.users.delete_one({"user_id": uid})
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    db.notifications.delete_many({"user_id": {"$in": admins}, "body": {"$regex": re.escape(email)}})
    lwu = (db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}) or {}).get("user_id")
    db.notifications.delete_many({"user_id": lwu, "body": {"$regex": re.escape(d["first"])}})


# --- Envio de arquivos pelo chat (cliente) ---
class TestChatFiles:
    def test_client_sends_text_fact(self, ctx):
        r = requests.post(f"{B}/legal-chat/me/messages", json={"text": FACT}, headers=ctx["cli"])
        assert r.status_code == 200, r.text

    def test_client_upload_image(self, ctx):
        r = requests.post(f"{B}/legal-chat/me/files", files={"file": ("foto_ctps.png", _png(), "image/png")}, data={"kind": "outros"}, headers=ctx["cli"])
        assert r.status_code == 200, r.text
        m = r.json()
        assert m.get("doc_id"), m
        ctx["img_doc"] = m["doc_id"]

    def test_client_upload_pdf(self, ctx):
        r = requests.post(f"{B}/legal-chat/me/files", files={"file": ("laudo_TEST.pdf", _pdf(), "application/pdf")}, data={"kind": "laudo"}, headers=ctx["cli"])
        assert r.status_code == 200, r.text
        ctx["pdf_doc"] = r.json()["doc_id"]

    def test_invalid_type_rejected(self, ctx):
        r = requests.post(f"{B}/legal-chat/me/files", files={"file": ("a.txt", b"hello", "text/plain")}, headers=ctx["cli"])
        assert r.status_code == 400 and r.json()["detail"] == "tipo_invalido"

    def test_too_big_rejected(self, ctx):
        r = requests.post(f"{B}/legal-chat/me/files", files={"file": ("big.pdf", b"0" * (20 * 1024 * 1024 + 10), "application/pdf")}, headers=ctx["cli"])
        assert r.status_code == 413, r.status_code

    def test_docs_listed_for_client(self, ctx):
        docs = requests.get(f"{B}/documents", headers=ctx["cli"]).json()
        ids = {d["doc_id"] for d in docs}
        assert ctx["img_doc"] in ids and ctx["pdf_doc"] in ids
        assert db.documents.find_one({"doc_id": ctx["pdf_doc"]})["legal_chat"] is True

    def test_messages_have_doc(self, ctx):
        msgs = requests.get(f"{B}/legal-chat/me", headers=ctx["cli"]).json()
        msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
        assert any(m.get("doc_id") == ctx["pdf_doc"] for m in msgs)

    def test_lawyer_opens_file_link(self, ctx):
        r = requests.post(f"{B}/legal-chat/{ctx['uid']}/files/{ctx['pdf_doc']}/link", headers=ctx["lw"])
        assert r.status_code == 200, r.text
        f = requests.get(r.json()["url"])
        assert f.status_code == 200 and f.content.startswith(b"%PDF")

    def test_lawyer_cannot_upload(self, ctx):
        r = requests.post(f"{B}/legal-chat/{ctx['uid']}/files", files={"file": ("x.png", _png(), "image/png")}, headers=ctx["lw"])
        assert r.status_code == 403 and r.json()["detail"] == "so_cliente"

    def test_no_terms_forbidden(self, ctx):
        db.users.update_one({"user_id": ctx["uid"]}, {"$unset": {"legal_terms_at": ""}})
        try:
            r = requests.post(f"{B}/legal-chat/me/files", files={"file": ("x.png", _png(), "image/png")}, headers=ctx["cli"])
            assert r.status_code == 403, r.text
        finally:
            db.users.update_one({"user_id": ctx["uid"]}, {"$set": {"legal_terms_at": datetime.now(timezone.utc)}})


# --- Pasta do cliente (advogado/equipe) ---
class TestFolder:
    def test_client_forbidden(self, ctx):
        assert requests.post(f"{B}/legal-chat/me/folder-link", headers=ctx["cli"]).status_code == 403

    def test_lawyer_folder_page_and_file(self, ctx):
        r = requests.post(f"{B}/legal-chat/{ctx['uid']}/folder-link", headers=ctx["lw"])
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert "/api/legal-folder/" in url
        h = requests.get(url)
        assert h.status_code == 200 and "text/html" in h.headers["content-type"]
        assert "laudo_TEST.pdf" in h.text and "foto_ctps.png" in h.text and ctx["first"] in h.text
        f = requests.get(f"{url}/{ctx['pdf_doc']}")
        assert f.status_code == 200 and f.content.startswith(b"%PDF")
        ctx["folder_url"] = url

    def test_admin_folder_link(self, ctx):
        r = requests.post(f"{B}/legal-chat/{ctx['uid']}/folder-link", headers=ctx["adm"])
        assert r.status_code == 200 and "/api/legal-folder/" in r.json()["url"]

    def test_invalid_token_404(self):
        assert requests.get(f"{B}/legal-folder/invalidtoken123").status_code == 404
        assert requests.get(f"{B}/legal-folder/invalidtoken123/doc_x").status_code == 404


# --- Petição pela IA (advogado) ---
class TestPetition:
    def test_non_lawyer_forbidden(self, ctx):
        assert requests.post(f"{B}/lawyer/clients/{ctx['uid']}/petition-draft", headers=ctx["cli"]).status_code == 403
        assert requests.post(f"{B}/lawyer/clients/{ctx['uid']}/petition-draft", headers=ctx["adm"]).status_code == 403

    def test_draft_uses_conversation(self, ctx):
        time.sleep(3)
        r = requests.post(f"{B}/lawyer/clients/{ctx['uid']}/petition-draft", headers=ctx["lw"], timeout=180)
        assert r.status_code == 200, r.text
        txt = r.json()["text"]
        ctx["draft"] = txt
        low = txt.lower()
        assert len(txt) > 500
        assert ("pedreiro" in low or "andaime" in low or "alfaville" in low), txt[:300]

    def test_save_short_422(self, ctx):
        assert requests.post(f"{B}/lawyer/clients/{ctx['uid']}/petition", json={"text": "curto"}, headers=ctx["lw"]).status_code == 422

    def test_save_pdf_internal(self, ctx):
        text = ctx.get("draft") or ("EXCELENTÍSSIMO SENHOR JUIZ. " * 20)
        r = requests.post(f"{B}/lawyer/clients/{ctx['uid']}/petition", json={"text": text}, headers=ctx["lw"], timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        d = db.documents.find_one({"doc_id": j["doc_id"]})
        assert d["legal_internal"] is True
        f = requests.get(j["url"])
        assert f.status_code == 200 and f.content.startswith(b"PK")  # iteração 82: petição em Word (.docx)
        ids = {x["doc_id"] for x in requests.get(f"{B}/documents", headers=ctx["cli"]).json()}
        assert j["doc_id"] not in ids
        # aparece na pasta do advogado
        h = requests.get(ctx["folder_url"]).text
        assert "Peticao inicial" in h
