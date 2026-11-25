# Iter 78: advogado sugere horários (reunião gratuita) -> cliente escolhe; prazo de resposta (SLA 24h) avisa a equipe; late=true em /admin/legal-chats
import asyncio, os, re, sys, uuid
from datetime import datetime, timedelta, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/')
B = BASE + "/api"
LW = "lw_carlos_mendes"
T0 = datetime.now(timezone.utc)
CREATED = {"users": [], "emails": [], "first": []}
LOOP = asyncio.new_event_loop()  # motor fica preso ao 1º loop: reusar o mesmo loop em todas as chamadas


def login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def signup(tag, legal=True):
    t = uuid.uuid4().hex[:6]
    email = f"test_it78_{tag}_{t}@example.com"
    first = f"TEST78{tag}{t}"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"{first} Cliente", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    p = r.json()
    uid = p["user"]["user_id"]
    CREATED["users"].append(uid); CREATED["emails"].append(email); CREATED["first"].append(first)
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735", "private_app_ack_at": now, "terms_ack_at": now, "legal_terms_at": now}})
    if legal:
        db.adhesions.insert_one({"adhesion_id": f"adh_t78{t}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": now})
    return uid, {"Authorization": f"Bearer {p['session_token']}"}, email


@pytest.fixture(scope="module")
def ctx():
    admin = login("equipe@inssfacil.com", "EquipeINSS2026")
    law = login("advogado@aposentei.com", "Advogado2026")
    uid, h, email = signup("jur")
    r = requests.post(f"{B}/admin/clients/{uid}/legal-lawyer", json={"lawyer_id": LW}, headers=admin)
    assert r.status_code == 200, r.text
    slots = [s["start"] for d in requests.get(f"{B}/lawyer/slots", headers=law).json() for s in d["slots"]]
    assert len(slots) >= 9
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    lw_uid = (db.lawyers.find_one({"lawyer_id": LW}) or {}).get("user_id")
    yield {"uid": uid, "h": h, "email": email, "admin": admin, "law": law, "slots": slots, "admins": admins, "lw_uid": lw_uid}
    # a reunião cria evento REAL no Google Agenda: apagar antes de remover o appointment
    evs = [a["google_event_id"] for a in db.appointments.find({"user_id": {"$in": CREATED["users"]}, "google_event_id": {"$ne": None}})]
    if evs:
        sys.path.insert(0, "/app/backend")
        import server  # noqa
        g = LOOP.run_until_complete(server._google_settings())
        svc = server._calendar_service(g["refresh_token"])
        for e in evs:
            try:
                svc.events().delete(calendarId="primary", eventId=e, sendUpdates="none").execute()
            except Exception as ex:
                print("gcal delete failed", e, ex)
    for u in CREATED["users"]:
        for c in ("adhesions", "legal_messages", "legal_meetings", "notifications", "user_sessions", "appointments"):
            db[c].delete_many({"user_id": u})
        db.users.delete_one({"user_id": u})
    for e in CREATED["emails"]:
        db.notifications.delete_many({"user_id": {"$in": admins}, "body": {"$regex": re.escape(e)}})
    for f in CREATED["first"]:
        db.notifications.delete_many({"user_id": lw_uid, "body": {"$regex": re.escape(f)}})


# Validação dos horários sugeridos
def test_propose_invalid(ctx):
    u = f"{B}/lawyer/clients/{ctx['uid']}/meeting-proposal"
    assert requests.post(u, json={"slots": []}, headers=ctx["law"]).json().get("detail") == "horarios_invalidos"
    r = requests.post(u, json={"slots": ctx["slots"][:6]}, headers=ctx["law"])
    assert r.status_code == 400 and r.json()["detail"] == "horarios_invalidos"
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    r = requests.post(u, json={"slots": [past, ctx["slots"][0]]}, headers=ctx["law"])
    assert r.status_code == 400 and r.json()["detail"] == "horarios_invalidos"


# Permissões: cliente/admin não podem propor; advogado só para cliente designado
def test_propose_permissions(ctx):
    assert requests.post(f"{B}/lawyer/clients/{ctx['uid']}/meeting-proposal", json={"slots": ctx["slots"][:1]}, headers=ctx["h"]).status_code == 403
    other, _, _ = signup("nolaw")
    assert requests.post(f"{B}/lawyer/clients/{other}/meeting-proposal", json={"slots": ctx["slots"][:1]}, headers=ctx["law"]).status_code == 404


# Proposta válida, substituição, mensagem sistema, notificação
def test_propose_and_replace(ctx):
    u = f"{B}/lawyer/clients/{ctx['uid']}/meeting-proposal"
    r1 = requests.post(u, json={"slots": ctx["slots"][:2]}, headers=ctx["law"])
    assert r1.status_code == 200, r1.text
    m1 = r1.json()["meeting_id"]
    r2 = requests.post(u, json={"slots": ctx["slots"][2:5]}, headers=ctx["law"])
    assert r2.status_code == 200, r2.text
    ctx["m1"], ctx["m2"] = m1, r2.json()["meeting_id"]
    assert db.legal_meetings.find_one({"meeting_id": m1})["status"] == "substituida"
    m2 = db.legal_meetings.find_one({"meeting_id": ctx["m2"]})
    assert m2["status"] == "proposta" and len(m2["proposed_slots"]) == 3 and m2["free"] is True and m2["price"] == 0
    sysm = list(db.legal_messages.find({"user_id": ctx["uid"], "sender": "sistema", "text": {"$regex": "sugeriu estes horários"}}))
    assert len(sysm) == 2
    assert db.notifications.count_documents({"user_id": ctx["uid"], "title": "Escolha o horário da reunião"}) == 2


# Cliente vê a proposta em GET /legal-chat/me
def test_chat_me_has_proposal(ctx):
    r = requests.get(f"{B}/legal-chat/me", headers=ctx["h"])
    assert r.status_code == 200, r.text
    props = [m for m in r.json()["meetings"] if m["status"] == "proposta"]
    assert len(props) == 1 and props[0]["meeting_id"] == ctx["m2"]
    ps = props[0]["proposed_slots"]
    assert len(ps) == 3
    ctx["ps"] = ps
    print("proposed_slots serialized as:", ps)
    # horário deve chegar com fuso (Z/+00:00) senão o app (new Date) interpreta como hora local
    assert all(x.endswith("Z") or re.search(r"[+-]\d\d:\d\d$", x) for x in ps), f"proposed_slots sem fuso: {ps}"


# Escolha: horário fora da proposta, outro usuário, proposta substituída
def test_choose_errors(ctx):
    ps = ctx.get("ps") or [m for m in requests.get(f"{B}/legal-chat/me", headers=ctx["h"]).json()["meetings"] if m["status"] == "proposta"][0]["proposed_slots"]
    ctx["ps"] = ps
    r = requests.post(f"{B}/legal-meetings/{ctx['m2']}/choose", json={"slot_start": ctx["slots"][7]}, headers=ctx["h"])
    assert r.status_code == 400 and r.json()["detail"] == "horario_nao_sugerido"
    _, h2, _ = signup("other")
    assert requests.post(f"{B}/legal-meetings/{ctx['m2']}/choose", json={"slot_start": ps[0]}, headers=h2).status_code == 404
    assert requests.post(f"{B}/legal-meetings/{ctx['m1']}/choose", json={"slot_start": ctx["slots"][0]}, headers=ctx["h"]).status_code == 404


# Escolha válida: cria appointment sem pagar R$150, status agendado, msg sistema, notifica advogado; 2a escolha -> 404/409
def test_choose_ok(ctx):
    pick = ctx["slots"][3]  # string com fuso -03:00 vinda de /lawyer/slots (mesmo instante de ps[1])
    r = requests.post(f"{B}/legal-meetings/{ctx['m2']}/choose", json={"slot_start": ctx["ps"][1]}, headers=ctx["h"])
    assert r.status_code == 200, r.text
    a = r.json()
    assert a.get("appointment_id") and a.get("lawyer_id") == LW
    appt = db.appointments.find_one({"appointment_id": a["appointment_id"]})
    exp = datetime.fromisoformat(pick).astimezone(timezone.utc).replace(tzinfo=None)
    assert appt and appt["user_id"] == ctx["uid"] and appt["scheduled_at"] == exp, (appt or {}).get("scheduled_at")
    m = db.legal_meetings.find_one({"meeting_id": ctx["m2"]})
    assert m["status"] == "agendado" and m["appointment_id"] == a["appointment_id"]
    assert not db.legal_meetings.find_one({"user_id": ctx["uid"], "status": "pago"})
    assert db.legal_messages.count_documents({"user_id": ctx["uid"], "sender": "sistema", "text": {"$regex": "Reunião gratuita marcada"}}) == 1
    if ctx["lw_uid"]:
        assert db.notifications.count_documents({"user_id": ctx["lw_uid"], "title": "Reunião marcada pelo cliente", "created_at": {"$gte": T0.replace(tzinfo=None)}}) >= 1
    r2 = requests.post(f"{B}/legal-meetings/{ctx['m2']}/choose", json={"slot_start": ctx["ps"][0]}, headers=ctx["h"])
    assert r2.status_code in (404, 409)
    # proposta não aparece mais; reunião agendada aparece
    st = {m["meeting_id"]: m["status"] for m in requests.get(f"{B}/legal-chat/me", headers=ctx["h"]).json()["meetings"]}
    assert st.get(ctx["m2"]) == "agendado"


def run_sla():
    sys.path.insert(0, "/app/backend")
    import server  # noqa
    async def go():
        await server._legal_sla_once()
        await asyncio.sleep(0.5)
    LOOP.run_until_complete(go())


def admin_alerts(email):
    return db.notifications.count_documents({"title": "Advogado sem responder", "body": {"$regex": re.escape(email)}})


# Prazo de resposta: >24h sem resposta -> cada admin 1 aviso; não duplica; late=true; respondido/recente -> sem aviso
def test_sla(ctx):
    late_uid, _, late_email = signup("late")
    ok_uid, _, ok_email = signup("answered")
    new_uid, _, new_email = signup("recent")
    for u in (late_uid, ok_uid, new_uid):
        requests.post(f"{B}/admin/clients/{u}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    old = datetime.now(timezone.utc) - timedelta(hours=30)
    # a designação gera msg 'sistema' agora; joga para antes (senão /admin/legal-chats considera a última msg = sistema e late=false)
    db.legal_messages.update_many({"user_id": {"$in": [late_uid, ok_uid, new_uid]}, "sender": "sistema"}, {"$set": {"created_at": old - timedelta(hours=1)}})
    mid = f"lm_t78{uuid.uuid4().hex[:8]}"
    db.legal_messages.insert_one({"msg_id": mid, "user_id": late_uid, "lawyer_id": LW, "sender": "paciente", "sender_name": "C", "text": "TEST_ oi", "created_at": old})
    db.legal_messages.insert_one({"msg_id": f"lm_t78{uuid.uuid4().hex[:8]}", "user_id": ok_uid, "lawyer_id": LW, "sender": "paciente", "sender_name": "C", "text": "TEST_ oi", "created_at": old})
    db.legal_messages.insert_one({"msg_id": f"lm_t78{uuid.uuid4().hex[:8]}", "user_id": ok_uid, "lawyer_id": LW, "sender": "medico", "sender_name": "Adv", "text": "TEST_ resp", "created_at": old + timedelta(hours=1)})
    db.legal_messages.insert_one({"msg_id": f"lm_t78{uuid.uuid4().hex[:8]}", "user_id": new_uid, "lawyer_id": LW, "sender": "paciente", "sender_name": "C", "text": "TEST_ oi", "created_at": datetime.now(timezone.utc) - timedelta(hours=2)})
    run_sla()
    n_admins = len(ctx["admins"])
    assert admin_alerts(late_email) == n_admins, (admin_alerts(late_email), n_admins)
    assert db.users.find_one({"user_id": late_uid})["legal_sla_alerted_for"] == mid
    assert admin_alerts(ok_email) == 0 and admin_alerts(new_email) == 0
    run_sla()
    assert admin_alerts(late_email) == n_admins  # não duplica
    rows = {r["user_id"]: r for r in requests.get(f"{B}/admin/legal-chats", headers=ctx["admin"]).json()}
    assert rows[late_uid]["late"] is True
    assert rows[ok_uid]["late"] is False and rows[new_uid]["late"] is False
    print("LATE_UID", late_uid)
