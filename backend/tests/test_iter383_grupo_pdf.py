# Iter383: PDF mensal do grupo (perfil Empresa) - POST /office/empresas/relatorio-link + GET /office-grupo/pdf/{ticket}.
# Requer: python tests/ui_setup_iter375.py setup (tokens em /tmp/iter375.json). Limpa só o que cria (ids devolvidos).
import io
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from pypdf import PdfReader

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CNPJ_FIL = "11222333000181"


def H(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _pdf_text(url):
    r = requests.get(BASE + url, timeout=60)
    assert r.status_code == 200, r.text[:300]
    assert r.headers["content-type"].startswith("application/pdf")
    txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
    return " ".join(txt.split())


@pytest.fixture(scope="module")
def ctx():
    try:
        d = json.load(open("/tmp/iter375.json"))
    except Exception:
        pytest.skip("rode ui_setup_iter375.py setup")
    st = {"lancs": [], "eids": [], "nfs": [], "users": [], "d": d}
    yield st
    e = d["empresa"]
    if st["lancs"]:
        db.gestao_lanc.delete_many({"office_id": e["office_id"], "lanc_id": {"$in": st["lancs"]}})
    if st["eids"]:
        db.office_empresas.delete_many({"office_id": e["office_id"], "eid": {"$in": st["eids"]}})
    if st["nfs"]:
        db.nfse_notas.delete_many({"office_id": e["office_id"], "nf_id": {"$in": st["nfs"]}})
    for u in st["users"]:
        db.users.delete_one({"user_id": u})
        db.office_members.delete_many({"office_id": e["office_id"], "user_id": u})
    db.office_invites.delete_many({"office_id": e["office_id"]})
    db.office_prefs.delete_many({"office_id": e["office_id"], "user_id": e["user_id"]})


def _lanc(t, tipo, valor, pago):
    r = requests.post(f"{API}/office/gestao/lancamentos", headers=H(t), json={"tipo": tipo, "descricao": f"TEST_{tipo}_{valor}", "valor": valor,
                                                                              "vencimento": date.today().isoformat(), "pago": pago}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["lanc_id"]


def _ativa(t, eid):
    r = requests.put(f"{API}/office/empresas/ativa", headers=H(t), json={"eid": eid}, timeout=30)
    assert r.status_code == 200 and r.json()["ativa"] == eid, r.text


# Permissões
class TestPermissoes:
    def test_contabil_403(self, ctx):
        r = requests.post(f"{API}/office/empresas/relatorio-link", headers=H(ctx["d"]["contabil"]["token"]), timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "EG-01", r.text

    def test_sem_auth_401(self):
        r = requests.post(f"{API}/office/empresas/relatorio-link", timeout=30)
        assert r.status_code in (401, 403)

    def test_ticket_invalido_401(self):
        r = requests.get(f"{API}/office-grupo/pdf/abc.def.ghi", timeout=30)
        assert r.status_code == 401 and r.json()["detail"]["codigo"] == "EG-07"

    def test_ticket_outra_aud_401(self):
        t = jwt.encode({"o": "x", "m": "2026-12", "aud": "outro", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, os.environ["JWT_SECRET"], algorithm="HS256")
        assert requests.get(f"{API}/office-grupo/pdf/{t}", timeout=30).status_code == 401

    def test_apoio_403(self, ctx):
        e = ctx["d"]["empresa"]
        uid = f"user_TEST_i383apoio{uuid.uuid4().hex[:6]}"
        em = f"{uid.lower()}@exemplo.com"
        now = datetime.now(timezone.utc)
        db.users.insert_one({"user_id": uid, "email": em, "name": "TEST_i383 apoio", "role": "patient", "created_at": now, "terms_ack_at": now,
                             "terms_ack_version": "2026-11-v7", "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
        ctx["users"].append(uid)
        tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
        inv = requests.post(f"{API}/office/invites", headers=H(e["token"]), json={"email": em, "role": "apoio"}, timeout=30)
        assert inv.status_code == 200, inv.text
        acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers=H(tok), timeout=30)
        assert acc.status_code == 200, acc.text
        r = requests.post(f"{API}/office/empresas/relatorio-link", headers=H(tok), timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "EG-02", r.text


# Somas do PDF (sede + TEST_ filial)
class TestPdf:
    def test_pdf_soma(self, ctx):
        e = ctx["d"]["empresa"]
        t = e["token"]
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Filial383", "cnpj": CNPJ_FIL, "tipo": "filial"}, timeout=30)
        assert r.status_code == 200, r.text
        fil = [x for x in r.json()["empresas"] if x["nome"] == "TEST_Filial383"][0]["eid"]
        ctx["eids"].append(fil)
        # sede
        _ativa(t, "principal")
        ctx["lancs"] += [_lanc(t, "receber", 1000, True), _lanc(t, "pagar", 300, True), _lanc(t, "receber", 50, False)]
        # filial
        _ativa(t, fil)
        ctx["lancs"] += [_lanc(t, "receber", 2000, True), _lanc(t, "pagar", 700, False), _lanc(t, "pagar", 125.5, True)]
        _ativa(t, "principal")
        # notas da filial no mês (+1 cancelada que não entra)
        for v, stt in ((400.0, "autorizada"), (600.25, "autorizada"), (999.0, "cancelada")):
            nid = f"nf_TEST_{uuid.uuid4().hex[:10]}"
            db.nfse_notas.insert_one({"nf_id": nid, "office_id": e["office_id"], "cnpj": CNPJ_FIL, "valor": v, "status": stt, "criado_em": datetime.now(timezone.utc), "referencia": nid})
            ctx["nfs"].append(nid)
        lk = requests.post(f"{API}/office/empresas/relatorio-link", headers=H(t), timeout=30)
        assert lk.status_code == 200, lk.text
        url = lk.json()["url"]
        assert url.startswith("/api/office-grupo/pdf/")
        txt = _pdf_text(url)
        ctx["txt"] = txt
        print(txt)
        for col in ("Empresa", "CNPJ", "Notas", "Faturado", "Recebido", "Pago", "A receber", "A pagar", "Total do grupo"):
            assert col in txt, col
        assert "TEST_Filial383" in txt and "11.222.333/0001-81" in txt
        # filial: 2 notas 1.000,25; recebido 2000; pago 125,50; a pagar 700
        assert "R$ 1.000,25" in txt
        assert "R$ 2.000,00" in txt and "R$ 125,50" in txt and "R$ 700,00" in txt
        # total: recebido 3000; pago 425,50; a receber 50; a pagar 700; saldo 2574,50
        assert "R$ 3.000,00" in txt
        assert "R$ 425,50" in txt
        assert "R$ 50,00" in txt
        assert "R$ 2.574,50" in txt
        assert "R$ 999,00" not in txt

    def test_resumo_consistente(self, ctx):
        e = ctx["d"]["empresa"]
        r = requests.get(f"{API}/office/empresas/resumo", headers=H(e["token"]), timeout=30)
        assert r.status_code == 200
        fil = [x for x in r.json()["itens"] if x["nome"] == "TEST_Filial383"][0]
        assert fil["notas"] == 2 and fil["faturado"] == 1000.25

    def test_mes_param(self, ctx):
        e = ctx["d"]["empresa"]
        lk = requests.post(f"{API}/office/empresas/relatorio-link?mes=2026-01", headers=H(e["token"]), timeout=30)
        assert lk.status_code == 200, lk.text
        txt = _pdf_text(lk.json()["url"])
        assert "01/2026" in txt and "R$ 3.000,00" not in txt
