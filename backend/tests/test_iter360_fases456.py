# Iter360: Fase 4 (agenda tipos/pessoa_nome/24h), Fase 5 (serviços novos + análise documental), Fase 6 (financeiro Asaas do escritório)
import os
import time
import uuid
from datetime import datetime, timedelta, timezone, date

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
NOVOS = ("peca-administrativa-previdenciaria", "recurso-administrativo-previdenciario", "parecer-exigencia-mob", "peca-judicial-previdenciaria",
         "recurso-judicial-previdenciario", "peca-administrativa-fiscal", "peca-judicial-fiscal", "analise-documental")
RELATO = ("Objetivo: verificar se os documentos do CNIS e carteira de trabalho comprovam 15 anos de carência para aposentadoria por idade urbana "
          "da segurada de 63 anos, com vínculos de 1995 a 2012 como auxiliar administrativa.")


def _user(tag, kind):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i360{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i360 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def ctx():
    out = {}
    for kind in ("escritorio", "contabil"):
        uid, _em, h = _user(kind[:3], kind)
        oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i360 {kind}", "kind": kind}, timeout=30).json()["office_id"]
        cl = requests.post(f"{API}/office/clients", headers=h, json={"name": f"TEST_i360 Cliente {kind}"}, timeout=30).json()["client_id"]
        out[kind] = {"uid": uid, "h": h, "oid": oid, "cl": cl}
    members = []
    for role in ("advogado", "apoio"):
        uid, em, h = _user(role[:3], "escritorio")
        inv = requests.post(f"{API}/office/invites", headers=out["escritorio"]["h"], json={"email": em, "role": role}, timeout=30)
        assert inv.status_code == 200, inv.text[:200]
        acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers=h, timeout=30)
        assert acc.status_code == 200, acc.text[:200]
        out[role] = {"uid": uid, "h": h}
        members.append(uid)
    yield out
    for k, v in out.items():
        if not isinstance(v, dict):
            continue
        if "oid" in v:
            for col in ("office_cases", "office_members", "office_clients", "office_agenda", "agenda", "case_events", "assento_presenca", "acesso_espaco_log",
                        "consumos", "peca_jobs", "pecas", "relatorios_simplificados", "subscriptions", "office_invites"):
                db[col].delete_many({"office_id": v["oid"]})
            db.offices.delete_one({"office_id": v["oid"], "name": {"$regex": "^TEST_i360"}})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i360"}})


# ---- Fase 4: agenda
def test_agenda_tipos_pessoa_nome_24h(ctx):
    h = ctx["escritorio"]["h"]
    d = (date.today() + timedelta(days=3)).isoformat()
    ids = []
    for hora, tipo, extra in (("00:00", "tarefa", {}), ("23:30", "outro", {"tipo_outro": "TEST_visita"}), ("12:00", "pericia", {"pessoa_nome": "TEST_João Avulso"}),
                              ("13:00", "audiencia", {"client_id": ctx["escritorio"]["cl"]})):
        r = requests.post(f"{API}/office/agenda", headers=h, json={"titulo": f"TEST_{tipo}", "data": d, "hora": hora, "tipo": tipo, "avisar": False, **extra}, timeout=30)
        assert r.status_code == 200, (hora, r.text[:300])
        ids.append(r.json().get("ag_id") or r.json().get("id"))
    mes = requests.get(f"{API}/office/agenda", headers=h, params={"mes": d[:7]}, timeout=30)
    assert mes.status_code == 200
    body = mes.json()
    itens = body if isinstance(body, list) else (body.get("itens") or body.get("compromissos") or [])
    by = {x["titulo"]: x for x in itens}
    assert by["TEST_pericia"]["cliente"] == "TEST_João Avulso"
    assert by["TEST_pericia"]["tipo"] == "pericia"
    assert by["TEST_outro"]["tipo_outro"] == "TEST_visita"
    assert by["TEST_tarefa"]["hora"] == "00:00" and by["TEST_outro"]["hora"] == "23:30"
    assert by["TEST_audiencia"]["cliente"] == "TEST_i360 Cliente escritorio"
    ctx["agenda_ids"] = ids


def test_agenda_tipo_invalido_422(ctx):
    r = requests.post(f"{API}/office/agenda", headers=ctx["escritorio"]["h"], json={"titulo": "TEST_x", "data": date.today().isoformat(), "hora": "10:00", "tipo": "festa"}, timeout=30)
    assert r.status_code == 422


def test_agenda_hora_invalida_422(ctx):
    r = requests.post(f"{API}/office/agenda", headers=ctx["escritorio"]["h"], json={"titulo": "TEST_x", "data": date.today().isoformat(), "hora": "24:00", "tipo": "tarefa"}, timeout=30)
    assert r.status_code == 422


# ---- Fase 6: financeiro
def test_fin_desligado(ctx):
    r = requests.get(f"{API}/office/financeiro", headers=ctx["escritorio"]["h"], timeout=30)
    assert r.status_code == 200 and r.json().get("ligado") is False, r.text[:200]


def test_fin_chave_invalida_422(ctx):
    r = requests.put(f"{API}/office/financeiro/asaas", headers=ctx["escritorio"]["h"], json={"api_key": "$aact_TEST_invalida_0000000000000", "ambiente": "sandbox"}, timeout=40)
    assert r.status_code == 422, r.text[:200]
    assert r.json()["detail"]["codigo"] == "FA-01"


def test_fin_nao_proprietario_403(ctx):
    r = requests.put(f"{API}/office/financeiro/asaas", headers=ctx["advogado"]["h"], json={"api_key": "$aact_TEST_invalida_0000000000000", "ambiente": "sandbox"}, timeout=40)
    assert r.status_code == 403, r.text[:200]
    r = requests.delete(f"{API}/office/financeiro/asaas", headers=ctx["advogado"]["h"], timeout=30)
    assert r.status_code == 403


def test_fin_apoio_get_403(ctx):
    r = requests.get(f"{API}/office/financeiro", headers=ctx["apoio"]["h"], timeout=30)
    assert r.status_code == 403, r.text[:200]


def test_fin_advogado_get_ok(ctx):
    r = requests.get(f"{API}/office/financeiro", headers=ctx["advogado"]["h"], timeout=30)
    assert r.status_code == 200 and r.json()["ligado"] is False


# ---- Fase 5: serviços novos
@pytest.mark.parametrize("kind", ["escritorio", "contabil"])
def test_servicos_novos_no_espaco(ctx, kind):
    r = requests.get(f"{API}/espaco/servicos", headers=ctx[kind]["h"], timeout=30)
    assert r.status_code == 200
    s = {x["slug"]: x for x in r.json()["servicos"]}
    falta = [x for x in NOVOS if x not in s]
    assert not falta, falta
    assert all(s[x]["pode"] for x in NOVOS)
    if kind == "contabil":
        assert s["peca-judicial-previdenciaria"].get("simplificado") is True


def test_servicos_novos_no_catalogo_info(ctx):
    # informativo: a prateleira /catalogo?perfil=escritorio não lista os novos (frontend usa lista própria PROPRIOS em CasosTrilha)
    r = requests.get(f"{API}/catalogo", params={"perfil": "escritorio"}, timeout=30)
    assert r.status_code == 200
    print("catalogo sem novos:", [x for x in NOVOS if x not in r.text])


def _job(c, slug, relato):
    cid = requests.post(f"{API}/office/cases", headers=c["h"], json={"title": f"TEST_i360 {slug}"}, timeout=30).json()["case_id"]
    db.consumos.insert_one({"office_id": c["oid"], "servico": slug, "status": "debitado", "at": datetime.now(timezone.utc), "key": f"TEST_i360_{uuid.uuid4().hex[:6]}", "creditos": 0})
    r = requests.post(f"{API}/office/cases/{cid}/pecas/job", headers=c["h"], json={"slug": slug, "relato": relato}, timeout=30)
    assert r.status_code == 200, r.text[:300]
    jid = r.json()["job_id"]
    j = {}
    for _ in range(50):
        time.sleep(4)
        j = requests.get(f"{API}/pecas/job/{jid}", headers=c["h"], timeout=30).json()
        if j.get("estado") != "gerando":
            break
    return cid, j


def test_analise_documental_relato_curto_422(ctx):
    c = ctx["escritorio"]
    cid = requests.post(f"{API}/office/cases", headers=c["h"], json={"title": "TEST_i360 curto"}, timeout=30).json()["case_id"]
    db.consumos.insert_one({"office_id": c["oid"], "servico": "analise-documental", "status": "debitado", "at": datetime.now(timezone.utc), "key": f"TEST_i360_{uuid.uuid4().hex[:6]}", "creditos": 0})
    r = requests.post(f"{API}/office/cases/{cid}/pecas", headers=c["h"], json={"slug": "analise-documental", "relato": "curto"}, timeout=30)
    assert r.status_code == 422


def test_analise_documental_relatorio(ctx):
    c = ctx["escritorio"]
    cid, j = _job(c, "analise-documental", RELATO)
    print("job", {k: str(v)[:200] for k, v in j.items()})
    assert j["estado"] == "pronto", j
    assert j.get("simplificado") is True and len(j.get("texto") or "") > 100
    salvo = requests.get(f"{API}/office/cases/{cid}/relatorio-simplificado", headers=c["h"], params={"slug": "analise-documental"}, timeout=30).json()
    assert salvo and salvo["texto"] == j["texto"]


def test_peca_judicial_prev_contabil_simplificado(ctx):
    c = ctx["contabil"]
    cid, j = _job(c, "peca-judicial-previdenciaria", RELATO)
    print("job", {k: str(v)[:200] for k, v in j.items()})
    assert j["estado"] == "pronto", j
    assert j.get("simplificado") is True and not j.get("peca_id")
