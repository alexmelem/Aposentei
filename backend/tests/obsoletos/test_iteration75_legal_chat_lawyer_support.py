# Iter 75: chat de dúvidas (IA + equipe), chat jurídico (texto/áudio + termo OAB/PA), reunião paga R$150, portal do advogado, acesso do advogado pelo admin
import io, math, os, struct, uuid, wave
from datetime import datetime, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/')
B = BASE + "/api"
CREATED = {"users": [], "meetings": [], "appts": [], "lawyers": []}


def login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def signup(tag):
    t = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"email": f"test_it75_{tag}_{t}@example.com", "password": "TEST_pass123", "name": f"TEST_IT75 {tag}", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    p = r.json()
    CREATED["users"].append(p["user"]["user_id"])
    return p["user"]["user_id"], {"Authorization": f"Bearer {p['session_token']}"}


def wav_bytes():
    buf = io.BytesIO()
    w = wave.open(buf, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(16000)))
    w.close()
    return buf.getvalue()


def _del_gcal(ids):
    """Apaga da Google Agenda real os eventos das reuniões de teste (sem mandar e-mail)."""
    if not ids:
        return
    try:
        import asyncio, sys
        sys.path.insert(0, "/app/backend")
        import server
        g = asyncio.new_event_loop().run_until_complete(server._google_settings())
        svc = server._calendar_service(g["refresh_token"])
        for i in ids:
            try:
                svc.events().delete(calendarId="primary", eventId=i, sendUpdates="none").execute()
            except Exception:
                pass
    except Exception as e:
        print("gcal cleanup skipped:", e)


@pytest.fixture(scope="module")
def ctx():
    now = datetime.now(timezone.utc)
    plain_uid, plain = signup("plain")
    jur_uid, jur = signup("jur")
    db.users.update_one({"user_id": jur_uid}, {"$set": {"cpf": "11144477735", "responsible_lawyer_id": "lw_carlos_mendes", "responsible_lawyer_name": "Carlos Mendes"}})
    db.adhesions.insert_one({"adhesion_id": f"adh_test75{uuid.uuid4().hex[:6]}", "user_id": jur_uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": now})
    db.triages.insert_one({"triage_id": f"tri_test75{uuid.uuid4().hex[:6]}", "user_id": jur_uid, "answers": {}, "created_at": now})
    db.documents.insert_one({"doc_id": f"doc_test75{uuid.uuid4().hex[:6]}", "user_id": jur_uid, "kind": "contrato_adesao", "generated": True, "signed": True, "created_at": now})
    yield {"plain_uid": plain_uid, "plain": plain, "jur_uid": jur_uid, "jur": jur, "admin": login("equipe@inssfacil.com", "EquipeINSS2026"),
           "law": login("advogado@aposentei.com", "Advogado2026")}
    _del_gcal([a.get("google_event_id") for uid in CREATED["users"] for a in db.appointments.find({"user_id": uid}, {"google_event_id": 1}) if a.get("google_event_id")])
    for uid in CREATED["users"]:
        for c in ("adhesions", "triages", "documents", "legal_messages", "legal_meetings", "support_messages", "notifications", "user_sessions", "appointments"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})
    for lid, luid in CREATED["lawyers"]:
        db.lawyers.delete_one({"lawyer_id": lid})
        if luid:
            db.users.delete_one({"user_id": luid}); db.user_sessions.delete_many({"user_id": luid})


# Vídeo dos planos com Range 206
def test_plans_video_range():
    r = requests.get(f"{B}/media/aposentei_planos_30s.mp4", headers={"Range": "bytes=0-1023"})
    assert r.status_code == 206, r.status_code
    assert r.headers.get("content-type", "").startswith("video/mp4")
    assert len(r.content) == 1024
    assert "content-range" in {k.lower() for k in r.headers}


# Chat de dúvidas: IA responde, equipe assume, IA cala por 30 min
def test_support_ai_then_team(ctx):
    r = requests.post(f"{B}/support/chat", json={"text": "Qual a diferença entre o plano jurídico e o de suporte administrativo?"}, headers=ctx["plain"], timeout=90)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["reply"] and len(d["reply"]["text"]) > 10 and d["reply"]["sender"] == "ai"
    lst = requests.get(f"{B}/admin/support-chats", headers=ctx["admin"]).json()
    row = next((x for x in lst if x["user_id"] == ctx["plain_uid"]), None)
    assert row and row["name"].startswith("TEST_IT75")
    t = requests.post(f"{B}/admin/support-chats/{ctx['plain_uid']}", json={"text": "TEST_ Oi, aqui é a equipe."}, headers=ctx["admin"])
    assert t.status_code == 200 and t.json()["sender"] == "team"
    r2 = requests.post(f"{B}/support/chat", json={"text": "Obrigado, e o preço?"}, headers=ctx["plain"], timeout=60)
    assert r2.status_code == 200 and r2.json()["reply"] is None
    h = requests.get(f"{B}/support/chat", headers=ctx["plain"]).json()
    assert [m["sender"] for m in h][-2:] == ["team", "user"]
    th = requests.get(f"{B}/admin/support-chats/{ctx['plain_uid']}", headers=ctx["admin"]).json()
    assert len(th) == 4


def test_support_admin_routes_need_admin(ctx):
    assert requests.get(f"{B}/admin/support-chats", headers=ctx["plain"]).status_code == 403


# Chat jurídico
def test_legal_chat_403_without_plan(ctx):
    r = requests.get(f"{B}/legal-chat/me", headers=ctx["plain"])
    assert r.status_code == 403 and r.json()["detail"] == "sem_plano_juridico"


def test_legal_chat_consent_and_messages(ctx):
    g = requests.get(f"{B}/legal-chat/me", headers=ctx["jur"]).json()
    assert g["consent_required"] is True and "OAB/PA" in g["consent_text"] and g["can_send"] is False and g["meeting_price"] == 150
    assert requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ oi"}, headers=ctx["jur"]).status_code == 403
    assert requests.post(f"{B}/legal-chat/me/consent", headers=ctx["jur"]).status_code == 200
    g = requests.get(f"{B}/legal-chat/me", headers=ctx["jur"]).json()
    assert g["consent_required"] is False and g["can_send"] is True and g["lawyer"]["name"]
    m = requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ Dúvida sobre meu caso"}, headers=ctx["jur"])
    assert m.status_code == 200 and m.json()["text"] == "TEST_ Dúvida sobre meu caso"


def test_legal_chat_audio(ctx):
    r = requests.post(f"{B}/legal-chat/me/audio", files={"audio": ("rec.wav", wav_bytes(), "audio/wav")}, headers=ctx["jur"], timeout=90)
    assert r.status_code == 200, r.text
    assert r.json()["text"].startswith("🎤")
    assert r.json().get("doc_id")


def test_lawyer_sees_client_and_replies(ctx):
    lst = requests.get(f"{B}/lawyer/clients", headers=ctx["law"]).json()
    row = next((x for x in lst if x["user_id"] == ctx["jur_uid"]), None)
    assert row and row["active"] is True and row["unread"] >= 1
    g = requests.get(f"{B}/legal-chat/{ctx['jur_uid']}", headers=ctx["law"]).json()
    assert g["role"] == "medico" and g["can_send"] is True and len(g["messages"]) >= 2
    m = requests.post(f"{B}/legal-chat/{ctx['jur_uid']}/messages", json={"text": "TEST_ resposta do advogado"}, headers=ctx["law"])
    assert m.status_code == 200
    # lawyer can't read a client of someone else
    assert requests.get(f"{B}/legal-chat/{ctx['plain_uid']}", headers=ctx["law"]).status_code == 404


def test_admin_legal_chat_read_only(ctx):
    g = requests.get(f"{B}/legal-chat/{ctx['jur_uid']}", headers=ctx["admin"])
    assert g.status_code == 200 and g.json()["role"] == "equipe" and g.json()["can_send"] is False
    assert requests.post(f"{B}/legal-chat/{ctx['jur_uid']}/messages", json={"text": "x"}, headers=ctx["admin"]).status_code == 403


# Reunião paga
def test_legal_meeting_403_without_plan(ctx):
    assert requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=ctx["plain"]).status_code == 403


def test_schedule_without_paid_meeting_402(ctx):
    slots = requests.get(f"{B}/lawyer/slots", headers=ctx["law"]).json()
    s = next(x["start"] for d in slots for x in d["slots"])
    r = requests.post(f"{B}/help-requests", json={"step": "TEST_", "slot_start": s}, headers=ctx["jur"])
    assert r.status_code == 402 and r.json()["detail"] == "reuniao_nao_paga", r.text
    r = requests.post(f"{B}/appointments", json={"scheduled_at": s, "topic": "TEST_", "lawyer_id": "lw_carlos_mendes"}, headers=ctx["jur"])
    assert r.status_code == 402, r.text


def test_legal_meeting_buy_and_409(ctx):
    r = requests.post(f"{B}/legal-meetings", json={"method": "cartao", "installments": 3}, headers=ctx["jur"], timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["price"] == 150 and d["status"] == "aguardando_pagamento" and d["invoice_url"] and d["asaas_payment_id"]
    r2 = requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=ctx["jur"], timeout=60)
    assert r2.status_code == 409 and r2.json()["detail"] == "reuniao_em_aberto"
    g = requests.get(f"{B}/legal-chat/me", headers=ctx["jur"]).json()
    assert any(m["meeting_id"] == d["meeting_id"] for m in g["meetings"])


# Advogado
def test_lawyer_routes_role_only(ctx):
    for h in (ctx["plain"], ctx["admin"]):
        for p in ("/lawyer/clients", "/lawyer/finance", "/lawyer/slots"):
            assert requests.get(B + p, headers=h).status_code == 403


def test_lawyer_finance(ctx):
    r = requests.get(f"{B}/lawyer/finance", headers=ctx["law"])
    assert r.status_code == 200
    d = r.json()
    assert set(d["totals"]) == {"recebido", "a_receber"} and isinstance(d["items"], list)


def test_lawyer_free_meeting(ctx):
    slots = requests.get(f"{B}/lawyer/slots", headers=ctx["law"]).json()
    s = [x["start"] for d in slots for x in d["slots"]][-1]
    r = requests.post(f"{B}/lawyer/clients/{ctx['jur_uid']}/meeting", json={"slot_start": s}, headers=ctx["law"])
    assert r.status_code == 200, r.text
    assert r.json().get("appointment_id")
    g = requests.get(f"{B}/legal-chat/me", headers=ctx["jur"]).json()
    assert any(m.get("free") and m["status"] == "agendado" for m in g["meetings"])
    assert any("sem custo" in m["text"] for m in g["messages"])


# Admin cria acesso do advogado
def test_admin_lawyer_account(ctx):
    assert requests.post(f"{B}/admin/lawyers/lw_ana_silva/account", json={"password": "TEST_pass123"}, headers=ctx["admin"]).json().get("detail") == "advogado_sem_email"
    lid = f"lw_test75_{uuid.uuid4().hex[:6]}"
    email = f"test_it75_law_{uuid.uuid4().hex[:6]}@example.com"
    db.lawyers.insert_one({"lawyer_id": lid, "name": "TEST_IT75 Advogado", "email": email})
    r = requests.post(f"{B}/admin/lawyers/{lid}/account", json={"password": "TEST_pass123"}, headers=ctx["admin"])
    assert r.status_code == 200 and r.json()["updated"] is False
    luid = db.lawyers.find_one({"lawyer_id": lid})["user_id"]
    CREATED["lawyers"].append((lid, luid))
    r = requests.post(f"{B}/admin/lawyers/{lid}/account", json={"password": "TEST_pass456"}, headers=ctx["admin"])
    assert r.status_code == 200 and r.json()["updated"] is True
    lg = requests.post(f"{B}/auth/login", json={"email": email, "password": "TEST_pass456"})
    assert lg.status_code == 200 and lg.json()["user"]["role"] == "lawyer"
    assert requests.post(f"{B}/admin/lawyers/{lid}/account", json={"password": "short"}, headers=ctx["admin"]).status_code == 422


def test_admin_clients_excludes_lawyer(ctx):
    r = requests.get(f"{B}/admin/clients", headers=ctx["admin"])
    assert r.status_code == 200
    rows = r.json() if isinstance(r.json(), list) else r.json().get("items", [])
    assert not any((x.get("email") or "") == "advogado@aposentei.com" for x in rows)


# Reunião paga libera um agendamento e consome o crédito
def test_paid_meeting_allows_one_schedule(ctx):
    db.legal_meetings.update_many({"user_id": ctx["jur_uid"], "status": "aguardando_pagamento"}, {"$set": {"status": "pago", "paid_at": datetime.now(timezone.utc)}})
    slots = requests.get(f"{B}/lawyer/slots", headers=ctx["law"]).json()
    s = [x["start"] for d in slots for x in d["slots"]][0]
    r = requests.post(f"{B}/help-requests", json={"step": "TEST_", "slot_start": s}, headers=ctx["jur"])
    assert r.status_code == 200, r.text
    assert db.legal_meetings.find_one({"user_id": ctx["jur_uid"], "status": "agendado", "free": False, "appointment_id": r.json()["appointment_id"]})
    s2 = [x["start"] for d in slots for x in d["slots"]][1]
    assert requests.post(f"{B}/help-requests", json={"step": "TEST_", "slot_start": s2}, headers=ctx["jur"]).status_code == 402
