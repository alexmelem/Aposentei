# Iter 77: filtro _no_inss (IA/resumos/documentos), aviso ao advogado por mensagem (+e-mail a cada 10 min), Provimento 205/2021,
# cliente só vê advogado designado, /admin/legal-chats, designação exige Plano Jurídico, cancelar reunião pendente
import os, re, sys, time, uuid
from datetime import datetime, timezone, timedelta
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/')
B = BASE + "/api"
LW = "lw_carlos_mendes"
CREATED = []
START = datetime.now(timezone.utc)


def login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def signup(tag):
    email = f"test_it77_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"TESTIT77{tag} Silva", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    p = r.json()
    CREATED.append(p["user"]["user_id"])
    return p["user"]["user_id"], {"Authorization": f"Bearer {p['session_token']}"}


def make_legal(uid):
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735"}})
    db.adhesions.insert_one({"adhesion_id": f"adh_test77{uuid.uuid4().hex[:6]}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": datetime.now(timezone.utc)})


def outside_meu(t):
    return re.sub(r"https?://\S+|[Mm]eu\s+INSS|INSS\s+Digital", "", t or "")


@pytest.fixture(scope="module")
def ctx():
    admin = login("equipe@inssfacil.com", "EquipeINSS2026")
    law = login("advogado@aposentei.com", "Advogado2026")
    lw_user = db.users.find_one({"email": "advogado@aposentei.com"}, {"user_id": 1})["user_id"]
    a_uid, a_h = signup("a")      # Plano Jurídico, recebe advogado
    make_legal(a_uid)
    n_uid, n_h = signup("n")      # sem plano
    yield {"admin": admin, "law": law, "lw_user": lw_user, "a": (a_uid, a_h), "n": (n_uid, n_h)}
    for u in CREATED:
        for c in ("adhesions", "legal_messages", "legal_meetings", "notifications", "user_sessions", "support_messages"):
            db[c].delete_many({"user_id": u})
        db.users.delete_one({"user_id": u})
    db.notifications.delete_many({"user_id": lw_user, "title": "Nova mensagem de cliente", "body": {"$regex": "^TESTIT77"}})
    db.notifications.delete_many({"title": "Designar advogado", "body": {"$regex": "TESTIT77"}})


# ---- Unidade: _no_inss
def _srv():
    sys.path.insert(0, "/app/backend")
    import server
    return server


@pytest.mark.parametrize("src", [
    "O INSS negou o pedido.", "Faça o pedido junto ao INSS hoje.", "O benefício do INSS (INSS) foi concedido.", "Ligue para o INSS no 135.",
    "Petição contra o INSS, réu INSS."])
def test_no_inss_removes(src):
    out = _srv()._no_inss(src)
    assert "INSS" not in out, (src, out)


def test_no_inss_keeps_links_and_meu_inss():
    s = _srv()
    t = "Entre no Meu INSS ou em https://meu.inss.gov.br/INSS/x e no app Meu INSS. O INSS analisa."
    out = s._no_inss(t)
    assert out.count("Meu INSS") == 2 and "https://meu.inss.gov.br/INSS/x" in out and "O INSS" not in out, out


# Streaming: o filtro é aplicado em cada pedaço (TextDelta) — pedaços quebrados ('Meu' + ' INSS', 'do' + ' INSS')
def test_no_inss_stream_chunk_boundaries():
    s = _srv()
    chunks = ["Abra o app Meu", " INSS", " e veja o pedido do", " INSS", "."]
    out = s._no_inss("".join(chunks))  # _stream_claude junta os pedaços (segura as 3 últimas palavras) antes de filtrar
    assert "Meu INSS" in out and "do Previdência" not in out, f"chunked output: {out!r}"


# ---- Provimento 205/2021
def test_legal_terms_provimento(ctx):
    s = _srv()
    assert "Provimento nº 205/2021" in s.LEGAL_TERMS and "O atendimento por chat está de acordo" in s.LEGAL_TERMS
    r = requests.get(f"{B}/legal-chat/me", headers=ctx["a"][1])
    assert r.status_code == 200, r.text
    assert "O atendimento por chat está de acordo com o Provimento nº 205/2021" in r.json()["consent_text"]


# ---- Designação exige Plano Jurídico
def test_assign_without_plan_409(ctx):
    r = requests.post(f"{B}/admin/clients/{ctx['n'][0]}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    assert r.status_code == 409 and r.json()["detail"] == "sem_plano_juridico", r.text


# ---- Cliente sem advogado: lista vazia
def test_lawyers_client_without_assignment(ctx):
    r = requests.get(f"{B}/lawyers", headers=ctx["a"][1])
    assert r.status_code == 200 and r.json() == [], r.text
    r2 = requests.get(f"{B}/lawyers/{LW}", headers=ctx["a"][1])
    assert r2.status_code == 404


# ---- /admin/legal-chats
def test_admin_legal_chats_perms_and_needs_lawyer(ctx):
    for h in (ctx["a"][1], ctx["law"]):
        assert requests.get(f"{B}/admin/legal-chats", headers=h).status_code == 403
    r = requests.get(f"{B}/admin/legal-chats", headers=ctx["admin"])
    assert r.status_code == 200, r.text
    rows = r.json()
    me = next((x for x in rows if x["user_id"] == ctx["a"][0]), None)
    assert me and me["needs_lawyer"] is True and me["active"] is True
    for k in ("name", "email", "lawyer_name", "last", "at", "count"):
        assert k in me
    idx = [i for i, x in enumerate(rows) if x["needs_lawyer"]]
    assert idx == list(range(len(idx))), "needs_lawyer devem vir primeiro"


def test_assign_ok_no_double_oab(ctx):
    uid, h = ctx["a"]
    r = requests.post(f"{B}/admin/clients/{uid}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    assert r.status_code == 200, r.text
    sysm = db.legal_messages.find_one({"user_id": uid, "sender": "sistema"})
    assert sysm and "OAB OAB" not in sysm["text"], sysm
    n = db.notifications.find_one({"user_id": uid, "title": "Chat com o advogado ativo"})
    assert n and "OAB OAB" not in n["body"]


def test_lawyers_client_only_assigned(ctx):
    h = ctx["a"][1]
    r = requests.get(f"{B}/lawyers", headers=h)
    assert r.status_code == 200
    assert [x["lawyer_id"] for x in r.json()] == [LW], r.text
    assert requests.get(f"{B}/lawyers/{LW}", headers=h).status_code == 200
    other = db.lawyers.find_one({"lawyer_id": {"$ne": LW}}, {"lawyer_id": 1})
    if other:
        assert requests.get(f"{B}/lawyers/{other['lawyer_id']}", headers=h).status_code == 404
    ra = requests.get(f"{B}/lawyers", headers=ctx["admin"])
    assert ra.status_code == 200 and len(ra.json()) == db.lawyers.count_documents({}) or len(ra.json()) == 50


def test_admin_sees_all_messages(ctx):
    uid = ctx["a"][0]
    r = requests.get(f"{B}/legal-chat/{uid}", headers=ctx["admin"])
    assert r.status_code == 200 and r.json()["role"] == "equipe" and r.json()["can_send"] is False
    assert len(r.json()["messages"]) >= 1


# ---- Notificação ao advogado
def _lw_notifs(ctx):
    return db.notifications.count_documents({"user_id": ctx["lw_user"], "title": "Nova mensagem de cliente", "body": {"$regex": "^TESTIT77a"}})


def test_lawyer_notified_each_message_email_throttled(ctx):
    uid, h = ctx["a"]
    requests.post(f"{B}/legal-chat/me/consent", headers=h)
    db.users.update_one({"user_id": uid}, {"$unset": {"legal_lawyer_seen_at": "", "lawyer_alerted_at": ""}})
    base = _lw_notifs(ctx)
    m1 = requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ msg 1"}, headers=h)
    assert m1.status_code == 200, m1.text
    time.sleep(2.5)
    assert _lw_notifs(ctx) == base + 1
    a1 = db.users.find_one({"user_id": uid})["lawyer_alerted_at"]
    assert a1
    m2 = requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ msg 2"}, headers=h)
    assert m2.status_code == 200
    time.sleep(2.5)
    assert _lw_notifs(ctx) == base + 2, "notificação a cada mensagem"
    assert db.users.find_one({"user_id": uid})["lawyer_alerted_at"] == a1, "e-mail não pode repetir dentro de 10 min"
    # após 10 min, novo e-mail
    db.users.update_one({"user_id": uid}, {"$set": {"lawyer_alerted_at": datetime.now(timezone.utc) - timedelta(minutes=11)}})
    requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ msg 3"}, headers=h)
    time.sleep(2.5)
    a3 = db.users.find_one({"user_id": uid})["lawyer_alerted_at"]
    assert a3.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc) - timedelta(minutes=1)


def test_lawyer_with_chat_open_not_notified(ctx):
    uid, h = ctx["a"]
    g = requests.get(f"{B}/legal-chat/{uid}", headers=ctx["law"])
    assert g.status_code == 200 and g.json()["role"] == "medico", g.text
    base = _lw_notifs(ctx)
    requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ msg aberta"}, headers=h)
    time.sleep(2.5)
    assert _lw_notifs(ctx) == base


# ---- Cancelar reunião pendente e trocar forma
def test_meeting_cancel_and_rebuy(ctx):
    uid, h = ctx["a"]
    r = requests.post(f"{B}/legal-meetings", json={"method": "cartao", "installments": 3}, headers=h)
    assert r.status_code == 200, r.text
    mid = r.json()["meeting_id"]
    assert requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=h).status_code == 409
    assert requests.post(f"{B}/legal-meetings/{mid}/cancel", headers=ctx["n"][1]).status_code == 404
    c = requests.post(f"{B}/legal-meetings/{mid}/cancel", headers=h)
    assert c.status_code == 200 and c.json()["ok"] is True
    assert db.legal_meetings.find_one({"meeting_id": mid})["status"] == "cancelado"
    assert requests.post(f"{B}/legal-meetings/{mid}/cancel", headers=h).status_code == 404
    g = requests.get(f"{B}/legal-chat/me", headers=h).json()
    assert mid not in [m["meeting_id"] for m in g["meetings"]]
    r2 = requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=h)
    assert r2.status_code == 200 and r2.json()["installments"] == 1, r2.text
    requests.post(f"{B}/legal-meetings/{r2.json()['meeting_id']}/cancel", headers=h)


def test_cancel_paid_meeting_blocked(ctx):
    uid, h = ctx["a"]
    mid = f"lmt_test77{uuid.uuid4().hex[:6]}"
    db.legal_meetings.insert_one({"meeting_id": mid, "user_id": uid, "status": "pago", "created_at": datetime.now(timezone.utc)})
    assert requests.post(f"{B}/legal-meetings/{mid}/cancel", headers=h).status_code == 404


# ---- Resumo do cliente (admin) sem INSS fora de 'Meu INSS'
def test_admin_client_summary_no_inss(ctx):
    uid = ctx["n"][0]
    db.users.update_one({"user_id": uid}, {"$set": {"path_choice": "sozinho"}})
    r = requests.get(f"{B}/admin/clients/{uid}", headers=ctx["admin"])
    assert r.status_code == 200, r.text
    s = r.json()["summary"]
    assert "INSS" not in outside_meu(s), s
    assert "Meu INSS" in s


# ---- IA: chat de dúvidas (usa _llm_send) e /ai/ask (stream)
def test_support_chat_ai_no_inss(ctx):
    r = requests.post(f"{B}/support/chat", json={"text": "O que o INSS faz e como peço aposentadoria no INSS? Responda citando o órgão pelo nome."}, headers=ctx["n"][1], timeout=90)
    assert r.status_code == 200, r.text
    reply = (r.json().get("reply") or {}).get("text") or ""
    print("SUPPORT REPLY:", reply)
    assert reply and "INSS" not in outside_meu(reply), reply


def test_ai_ask_stream_no_inss(ctx):
    r = requests.post(f"{B}/ai/ask", json={"question": "Explique em 3 frases o que é o INSS e como pedir aposentadoria no INSS pelo Meu INSS."}, headers=ctx["n"][1], timeout=120, stream=True)
    assert r.status_code == 200
    out = ""
    for line in r.iter_lines(decode_unicode=True):
        if line and line.startswith("data: "):
            d = line[6:]
            if d == "[DONE]":
                break
            out += d
    print("AI ASK:", out)
    assert out and "[Erro" not in out
    assert "INSS" not in outside_meu(out.replace("\\n", "\n")), out
    assert "Meu Previdência" not in out and "do Previdência Social" not in out, out


# ---- Legado /api/chat: cliente não deveria falar com advogado não designado (requisito D)
def test_legacy_chat_blocks_unassigned_lawyer(ctx):
    uid, h = ctx["n"]
    r = requests.post(f"{B}/chat", json={"lawyer_id": LW, "text": "TEST_ legado"}, headers=h)
    db.chat_messages.delete_many({"user_id": uid})
    assert r.status_code in (403, 404), f"cliente sem advogado designado conseguiu mandar mensagem a {LW}: {r.status_code}"
