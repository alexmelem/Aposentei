# Iter251: parecer em Word/PDF — tempo especial (escritório jurídico, contabil técnico, consumidor técnico) e conferência de documentos.
# Dados TEST_ plantados (sem IA) + 1 job real (_te_job) escritório e contabil para validar parecer.tipo. Tudo apagado por id no fim.
import io
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from docx import Document
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
import tempo_especial as te  # noqa: E402
import criterios as crit  # noqa: E402

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CLEAN = {"users": [], "offices": [], "te": [], "confs": []}


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk_user(tag, role="user"):
    uid = f"TEST_u251{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It251 {tag}", "role": role, "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def mk_office(tag, kind, role="user"):
    uid, tok = mk_user(tag, role)
    oid = "TEST_of251_" + uuid.uuid4().hex[:8]
    db.offices.insert_one({"office_id": oid, "name": f"TEST_ {kind} {tag}", "kind": kind, "owner_user_id": uid, "active": True, "created_at": now(),
                           **({"cnpj": "11222333000181"} if kind != "escritorio" else {})})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now()})
    CLEAN["offices"].append(oid)
    return uid, oid, tok


def parecer(tipo):
    return {"ementa": "TEST_ EMENTA_TXT tempo especial ruído", "relatorio": "TEST_ RELATORIO_TXT CNIS e PPP", "fundamentacao": ["TEST_ FUND1 art. 57", "TEST_ FUND2 Tema 555"],
            "conclusao": "TEST_ CONCL_TXT reconhecimento", "ressalvas": ["TEST_ RESSALVA1"], "tipo": tipo,
            "aviso": te.AVISO_PARECER if tipo == "juridico" else te.AVISO_PARECER_TEC}


def plant_te(uid, oid, status="pronto", pa="juridico"):
    tid = "TEST_te251_" + uuid.uuid4().hex[:8]
    res = {"segurado": "TEST_ JOAO", "conclusao": {"possibilidade": "Possível", "fundamento": "TEST_"}, "itens": [], "aviso": "TEST_"}
    if pa:
        res["parecer"] = parecer(pa)
    db.tempo_especial.insert_one({"te_id": tid, "user_id": uid, "office_id": oid, "status": status, "created_at": now(), "documentos": {"cnis": 1, "ppp": 1},
                                  **({"resultado": res} if status == "pronto" else {})})
    CLEAN["te"].append(tid)
    return tid


def docx_text(b):
    d = Document(io.BytesIO(b))
    return "\n".join(p.text for p in d.paragraphs)


def pdf_text(b):
    from pypdf import PdfReader
    return " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for t in CLEAN["te"]:
        db.tempo_especial.delete_one({"te_id": t})
    for c in CLEAN["confs"]:
        db.conferences.delete_one({"conf_id": c})
    for oid in CLEAN["offices"]:
        for c in ("offices", "office_members", "tempo_especial"):
            db[c].delete_many({"office_id": oid})
    for uid in CLEAN["users"]:
        for c in ("tempo_especial", "notifications", "ai_custos", "acesso_sessoes", "acesso_espaco_log", "ia_consumo"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


# --- unidade: normalizar
def test_normalizar_tipos():
    out = {"itens": [{"requisito": "x", "situacao": "Cumprido"}], "parecer": {"ementa": "e", "fundamentacao": ["f"], "conclusao": "c"}}
    assert te.normalizar(out, True)["parecer"]["tipo"] == "juridico"
    assert te.normalizar(out, False, tecnico=True)["parecer"]["tipo"] == "tecnico"
    assert "parecer" not in te.normalizar(out, False)


# --- escritório (jurídico)
class TestOfficeParecer:
    def test_docx_juridico(self):
        uid, oid, tok = mk_office("esc", "escritorio")
        tid = plant_te(uid, oid)
        r = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"].startswith(DOCX_MIME)
        assert 'attachment; filename="parecer_tempo_especial.docx"' in r.headers.get("content-disposition", "")
        txt = docx_text(r.content)
        for k in ("Parecer jurídico", "EMENTA", "FUNDAMENTAÇÃO", "CONCLUSÃO", "OAB nº", "É o parecer.", "TEST_ FUND2 Tema 555", "TEST_ RESSALVA1", "TEST_ JOAO", "TEST_ It251 esc"):
            assert k in txt, k
        # ?token= (sem cabeçalho) e pdf
        p = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=pdf&token={tok}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:300]
        assert "inline" in p.headers.get("content-disposition", "")
        pt = pdf_text(p.content)
        assert "EMENTA" in pt and "OAB" in pt
        # default formato = docx
        d = requests.get(f"{API}/office/tempo-especial/{tid}/parecer", headers=H(tok), timeout=60)
        assert d.status_code == 200 and d.content[:2] == b"PK"
        # outro escritório -> 404
        _, _, tok2 = mk_office("esc2", "escritorio")
        o = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=docx", headers=H(tok2), timeout=30)
        assert o.status_code == 404
        # sem autenticação -> 401
        assert requests.get(f"{API}/office/tempo-especial/{tid}/parecer", timeout=30).status_code == 401

    def test_nao_pronto_409(self):
        uid, oid, tok = mk_office("np", "escritorio")
        t1 = plant_te(uid, oid, status="processando")
        r = requests.get(f"{API}/office/tempo-especial/{t1}/parecer?formato=docx", headers=H(tok), timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TE-04"
        t2 = plant_te(uid, oid, pa=None)  # pronto sem parecer
        r2 = requests.get(f"{API}/office/tempo-especial/{t2}/parecer?formato=pdf", headers=H(tok), timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "TE-04"

    def test_contabil_tecnico_sem_oab(self):
        uid, oid, tok = mk_office("cont", "contabil")
        tid = plant_te(uid, oid, pa="tecnico")
        r = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200, r.text[:300]
        txt = docx_text(r.content)
        assert "Parecer técnico" in txt and "EMENTA" in txt
        assert "OAB" not in txt and "É o parecer." not in txt


# --- consumidor (técnico)
class TestConsumidorParecer:
    def test_docx_pdf_tecnico(self):
        uid, tok = mk_user("cons")
        tid = plant_te(uid, None, pa="tecnico")
        r = requests.get(f"{API}/tempo-especial/consumidor/{tid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"].startswith(DOCX_MIME)
        txt = docx_text(r.content)
        assert "Parecer técnico – tempo especial" in txt and "EMENTA" in txt and "CONCLUSÃO" in txt
        assert "OAB" not in txt
        assert te.AVISO_PARECER_TEC in txt
        p = requests.get(f"{API}/tempo-especial/consumidor/{tid}/parecer?formato=pdf&token={tok}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        assert "OAB" not in pdf_text(p.content)
        _, tok2 = mk_user("cons2")
        assert requests.get(f"{API}/tempo-especial/consumidor/{tid}/parecer", headers=H(tok2), timeout=30).status_code == 404

    def test_consumidor_nao_ve_te_do_escritorio(self):
        uid, oid, tok = mk_office("mix", "escritorio")
        tid = plant_te(uid, oid)
        assert requests.get(f"{API}/tempo-especial/consumidor/{tid}/parecer", headers=H(tok), timeout=30).status_code == 404

    def test_ultimo_expoe_parecer(self):
        uid, tok = mk_user("ult")
        tid = plant_te(uid, None, pa="tecnico")
        j = requests.get(f"{API}/tempo-especial/consumidor/ultimo", headers=H(tok), timeout=30).json()
        assert j["te_id"] == tid and j["resultado"]["parecer"]["tipo"] == "tecnico"


# --- conferência de documentos
class TestConferenceParecer:
    def _conf(self, uid, status="pronto"):
        cid = "TEST_conf251_" + uuid.uuid4().hex[:8]
        crs = crit.normalizar(crit.lista({"cnis"}, "conferencia"), [{"id": "cnis_carencia", "resposta": "TEST_ CRIT_RESP", "favoravel": True}])
        db.conferences.insert_one({"conf_id": cid, "user_id": uid, "status": status, "created_at": now(), "docs": ["cnis", "ppp"],
                                   "result": {"beneficio": "TEST_ Aposentadoria", "resumo_cliente": "TEST_ RESUMO",
                                              "itens": [{"requisito": "TEST_ REQ1", "situacao": "Não Cumprido", "detalhe": "TEST_ DET", "base_legal": "art. 25", "como_corrigir": "TEST_ CORRIGIR"},
                                                        {"requisito": "TEST_ REQ2", "situacao": "Cumprido", "como_corrigir": "TEST_ NAO_MOSTRAR"}],
                                              "criterios": crs, "pontos_favoraveis": ["TEST_ PONTO_FAV"], "conclusao": "TEST_ CONCLUSAO_CONF",
                                              "conclusao_especial": {"possibilidade": "Possível", "fundamento": "TEST_ CE"}}})
        CLEAN["confs"].append(cid)
        return cid

    def test_docx_pdf(self):
        uid, tok = mk_user("conf")
        cid = self._conf(uid)
        r = requests.get(f"{API}/conference/{cid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"].startswith(DOCX_MIME)
        assert 'attachment; filename="parecer_documentos.docx"' in r.headers.get("content-disposition", "")
        txt = docx_text(r.content)
        for k in ("Parecer técnico – análise dos documentos", "EMENTA", "FUNDAMENTAÇÃO", "CONCLUSÃO", "TEST_ REQ1", "TEST_ CORRIGIR", "TEST_ CRIT_RESP",
                  "TEST_ PONTO_FAV", "TEST_ CONCLUSAO_CONF", "Tempo especial: Possível", "TEST_ It251 conf"):
            assert k in txt, k
        assert "TEST_ NAO_MOSTRAR" not in txt and "OAB" not in txt
        p = requests.get(f"{API}/conference/{cid}/parecer?formato=pdf&token={tok}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:300]
        assert "TEST_ PONTO_FAV" in pdf_text(p.content)

    def test_outro_usuario_e_nao_pronto_404(self):
        uid, tok = mk_user("confa")
        cid = self._conf(uid)
        _, tok2 = mk_user("confb")
        assert requests.get(f"{API}/conference/{cid}/parecer", headers=H(tok2), timeout=30).status_code == 404
        cid2 = self._conf(uid, status="processando")
        assert requests.get(f"{API}/conference/{cid2}/parecer", headers=H(tok), timeout=30).status_code == 404
        assert requests.get(f"{API}/conference/{cid}/parecer", timeout=30).status_code == 401


# --- _te_job real (IA): escritório -> jurídico, contabil -> técnico
def _pdf(linhas):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    cv = canvas.Canvas(b, pagesize=A4)
    y = 800
    for ln in linhas:
        cv.drawString(40, y, ln)
        y -= 16
    cv.save()
    return b.getvalue()


CNIS = ["CNIS - EXTRATO PREVIDENCIARIO (TEST_ FICTICIO)", "Nome: TEST_ JOAO DA SILVA  Nascimento 10/05/1970  Sexo M",
        "Seq 1  Empregador: TEST_ METALURGICA ALFA LTDA  Inicio 01/03/1990  Fim 31/12/2005", "Seq 2  Empregador: TEST_ QUIMICA BETA SA  Inicio 01/02/2006  Fim 30/06/2020"]
CTPS = ["CARTEIRA DE TRABALHO (TEST_ FICTICIO)", "Empregador: TEST_ METALURGICA ALFA LTDA  Cargo: Soldador  Admissao 01/03/1990  Saida 31/12/2005"]
PPP = ["PPP (TEST_ FICTICIO)", "Empresa: TEST_ METALURGICA ALFA LTDA  Trabalhador: TEST_ JOAO DA SILVA", "Periodo 01/03/1990 a 31/12/2005  Cargo: Soldador",
       "Fator de risco: Ruido 92 dB(A)  Tecnica: NHO-01  EPI eficaz: S", "Responsavel registros ambientais: TEST_ Eng. CREA 0000", "Assinado em 10/01/2021"]


def _job(kind):
    uid, oid, tok = mk_office("job" + kind[:3], kind, role="admin")
    files = [("cnis", ("TEST_cnis.pdf", _pdf(CNIS), "application/pdf")), ("ctps", ("TEST_ctps.pdf", _pdf(CTPS), "application/pdf")),
             ("ppp", ("TEST_ppp.pdf", _pdf(PPP), "application/pdf"))]
    r = requests.post(f"{API}/office/tempo-especial", headers=H(tok), files=files, timeout=60)
    assert r.status_code == 202, r.text
    tid = r.json()["te_id"]
    CLEAN["te"].append(tid)
    o = {}
    for _ in range(60):
        time.sleep(5)
        o = db.tempo_especial.find_one({"te_id": tid}, {"_id": 0}) or {}
        if o.get("status") != "processando":
            break
    assert o.get("status") == "pronto", o.get("status")
    return tid, tok, o


class TestJobEscritorio:
    def test_job_escritorio_juridico(self):
        tid, tok, o = _job("escritorio")
        pa = o["resultado"].get("parecer")
        assert pa and pa["tipo"] == "juridico" and pa["ementa"] and pa["fundamentacao"]
        r = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200 and "OAB nº" in docx_text(r.content)


class TestJobContabil:
    def test_job_contabil_tecnico(self):
        tid, tok, o = _job("contabil")
        pa = o["resultado"].get("parecer")
        assert pa and pa["tipo"] == "tecnico" and pa["aviso"] == te.AVISO_PARECER_TEC
        r = requests.get(f"{API}/office/tempo-especial/{tid}/parecer?formato=docx", headers=H(tok), timeout=60)
        assert r.status_code == 200 and "OAB" not in docx_text(r.content)
