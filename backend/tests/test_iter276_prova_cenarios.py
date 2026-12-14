# Iter276: tempo único (regras = quadro), leitura da prova (magistério/laudo/rural) confirma o tipo, cenários no PDF da conferência/parecer.
import io
import os
import time
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
now = lambda: datetime.now(timezone.utc)  # noqa: E731


def _pdf(linhas):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=A4); y = 800
    for l in linhas:
        c.drawString(40, y, l); y -= 18
    c.save(); return b.getvalue()


def _setup(tag):
    uid = f"TEST_u276{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It276", "role": "user", "perfil_inicial": "anterior", "sexo": "M",
                         "deficiencia": {"tem": False}, "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now(), "onboarding_done": True})
    ent = {"sexo": "M", "nascimento": "1966-12-11", "tc_anos": 35, "tc_meses": 0, "tc_ec_anos": 29, "tc_ec_meses": 10, "media_centavos": 500000, "categoria": "geral"}
    db.simulacoes.insert_one({"user_id": uid, "entrada": ent, "resultado": {"regras": [{"nome": "TEST"}]},
                              "leitura": {"vinculos": [{"empregador": "TEST Metalurgica Alfa", "inicio": "1990-01-01", "fim": "2005-06-30"},
                                                       {"empregador": "TEST ESCOLA ESTADUAL", "inicio": "2006-01-01", "fim": "2024-12-31"}]}, "created_at": now()})
    cid = "TEST_cf_" + uuid.uuid4().hex[:8]
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "status": "pronto", "docs": ["cnis"], "created_at": now(), "done_at": now(),
                               "result": {"beneficio": "TEST Aposentadoria", "itens": [{"requisito": "TEST Carência", "situacao": "Cumprido", "documentos": []}], "conclusao": "TEST"}})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    s = requests.Session(); s.headers.update({"Authorization": f"Bearer {tok}"})
    return {"uid": uid, "cid": cid, "s": s}


def _cleanup(d):
    uid = d["uid"]
    for c in ("tempo_tipos", "documents", "notifications"):
        db[c].delete_many({"user_id": uid})
    db.conferences.delete_one({"conf_id": d["cid"], "user_id": uid})
    db.simulacoes.delete_one({"user_id": uid})
    db.users.delete_one({"user_id": uid})


def _quadro(d):
    r = d["s"].get(f"{API}/tempo/quadro", timeout=60); assert r.status_code == 200, r.text
    return r.json()


def _esperar(d, cond, n=24):
    q = None
    for _ in range(n):
        q = _quadro(d)
        if cond(q["quadro"]["periodos"]):
            return q
        time.sleep(5)
    return q


def _upload(d, nome, conteudo, kind):
    r = d["s"].post(f"{API}/upload", files={"file": (nome, conteudo, "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code in (200, 201), r.text


DEC = ["DECLARACAO", "Declaramos que TEST It276 exerceu o cargo de PROFESSOR na educacao basica (ensino fundamental)",
       "na TEST ESCOLA ESTADUAL, no periodo de 01/01/2006 a 31/12/2024, em funcoes de magisterio."]


@pytest.fixture(scope="module")
def u1():
    d = _setup("a"); yield d; _cleanup(d)


class TestTempoUnico:
    def test_regras_usam_tempo_do_quadro(self, u1):
        q = _quadro(u1)
        tot = next(t for t in q["quadro"]["totais"] if t["rotulo"].startswith("Até a DER"))["simples"]
        assert tot[:2] == [34, 6], tot
        r = u1["s"].get(f"{API}/conference/{u1['cid']}/regras", timeout=60); assert r.status_code == 200
        txt = str(r.json())
        assert "tem 34 anos e 6 meses" in txt, "regras não citam 34a6m"
        assert "tem 35 anos e 0 meses" not in txt


class TestProvaMagisterioELaudo:
    def test_declaracao_confirma_professor(self, u1):
        _upload(u1, "TEST_declaracao.pdf", _pdf(DEC), "declaracao_magisterio")
        q = _esperar(u1, lambda ps: any(p["origem"] == "documento" for p in ps))
        esc = q["quadro"]["periodos"][1]
        assert esc["origem"] == "documento", esc
        assert esc["tipo"] == "professor" and esc.get("confirmado") is True
        assert esc["motivo"].startswith("Confirmado pela declaração de magistério"), esc["motivo"]
        assert q["quadro"]["periodos"][0]["tipo"] == "comum"

    def test_laudo_nao_sobrepoe_declaracao(self, u1):
        lau = _pdf(["LAUDO MEDICO", "Paciente TEST It276 apresenta deficiencia fisica de grau moderado (CID T90)", "com inicio em 10/03/2010."])
        _upload(u1, "TEST_laudo.pdf", lau, "laudo")
        q = _esperar(u1, lambda ps: False, n=1)
        for _ in range(18):  # laudo lido aparece nas provas; a escola continua professor
            time.sleep(5)
            ds = list(db.documents.find({"user_id": u1["uid"], "kind": "laudo"}, {"prova_lida": 1}))
            if ds and all(isinstance(x.get("prova_lida"), dict) for x in ds):
                break
        q = _quadro(u1)
        esc, met = q["quadro"]["periodos"][1], q["quadro"]["periodos"][0]
        assert esc["tipo"] == "professor" and "magistério" in esc["motivo"], esc
        assert met["tipo"] == "comum", met  # vínculo terminou em 2005, antes do laudo (2010)

    def test_pdf_tem_cenarios_sem_tag_crua(self, u1):
        from pypdf import PdfReader
        for path in ("pdf", "parecer"):
            r = u1["s"].get(f"{API}/conference/{u1['cid']}/{path}", timeout=180)
            assert r.status_code == 200, (path, r.status_code, r.text[:200])
            if "pdf" not in (r.headers.get("content-type") or ""):
                continue
            txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
            assert "Com e sem cada tipo" in txt, f"{path}: seção de cenários ausente"
            assert "<b>" not in txt and "</b>" not in txt, f"{path}: tag <b> crua"
            assert "Sem Professor" in txt or "Sem professor" in txt, f"{path}: cartão 'Sem Professor' ausente"


@pytest.fixture(scope="module")
def u2():
    d = _setup("b"); yield d; _cleanup(d)


class TestLaudoEEscolhaCliente:
    def test_cliente_escolhe_professor_e_ganha_confirmado(self, u2):
        q = _quadro(u2)
        ch = q["quadro"]["periodos"][1]["chave"]
        r = u2["s"].put(f"{API}/tempo/tipo", json={"chave": ch, "tipo": "professor"}, timeout=60); assert r.status_code == 200, r.text
        _upload(u2, "TEST_declaracao.pdf", _pdf(DEC), "declaracao_magisterio")
        q = _esperar(u2, lambda ps: "Confirmado" in ps[1]["motivo"])
        esc = q["quadro"]["periodos"][1]
        assert esc["origem"] == "cliente" and esc["tipo"] == "professor", esc
        assert esc["motivo"].startswith("Escolhido por você · Confirmado pela declaração de magistério"), esc["motivo"]
        assert esc.get("confirmado") is True

    def test_laudo_vira_deficiente_com_grau(self, u2):
        lau = _pdf(["LAUDO MEDICO", "Paciente TEST It276 apresenta deficiencia fisica de grau grave (CID T90)", "com inicio em 15/02/1998."])
        _upload(u2, "TEST_laudo.pdf", lau, "laudo")
        q = _esperar(u2, lambda ps: ps[0]["origem"] == "documento")
        ps = q["quadro"]["periodos"]
        # o vínculo é dividido no início da deficiência: antes Normal, depois Deficiente
        assert ps[0]["tipo"] == "comum" and ps[0]["fim"] == "14/02/1998", ps[0]
        met = ps[1]
        assert met["origem"] == "documento" and met["tipo"] == "deficiente" and met["inicio"] == "15/02/1998", met
        assert met.get("grau") == "grave", met
        assert met["motivo"].startswith("Confirmado pelo laudo (deficiência desde"), met["motivo"]
        assert ps[2]["origem"] == "cliente"  # escolha do cliente continua valendo
