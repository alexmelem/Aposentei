# Iter272: CTC (regime próprio) somada na simulação, Regras na Conferência (GET /conference/{id}/regras + PDF) e Tempo sem pendência (comp_pendentes).
# Cria um usuário TEST_ com pedido pago de simulacao-beneficio, envia o /tmp/cnis.pdf real e uma CTC de teste; apaga tudo por id no fim.
import io
import os
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
ST = {}


def now():
    return datetime.now(timezone.utc)


def _ctc_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 800
    for ln in ["CERTIDAO DE TEMPO DE CONTRIBUICAO - CTC", "Regime Proprio de Previdencia Social - Prefeitura Municipal de TEST_Cidade",
               "Orgao: Prefeitura Municipal de TEST_Cidade", "Servidor: TEST_ Fulano", "Periodo certificado: 01/01/1980 a 31/12/1984",
               "Tempo liquido: 1826 dias", "Certificamos, para fins de contagem reciproca (Lei 8.213/1991, art. 94)."]:
        c.drawString(40, y, ln)
        y -= 22
    c.save()
    return b.getvalue()


@pytest.fixture(scope="module")
def ctx():
    uid = "TEST_u272_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It272", "role": "user", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    pid = "TEST_ped272_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now(), "created_at": now()})
    cid = "TEST_cf272_" + uuid.uuid4().hex[:8]
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "docs": [], "created_at": now(),
                               "result": {"beneficio": "Aposentadoria", "itens": [{"requisito": "Tempo", "situacao": "Cumprido", "detalhe": "TEST_"}], "sintese": "TEST_", "conclusao": "TEST_"}})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    d = {"uid": uid, "pid": pid, "cid": cid, "tok": tok, "s": s, "docs": []}
    yield d
    for did in d["docs"]:
        s.delete(f"{API}/documents/{did}", timeout=30)
    db.documents.delete_many({"doc_id": {"$in": d["docs"]}, "user_id": uid})
    db.users.delete_one({"user_id": uid})
    db.servico_pedidos.delete_one({"pedido_id": pid})
    db.conferences.delete_one({"conf_id": cid})
    db.simulacoes.delete_one({"user_id": uid})
    db.ilim_pf_usos.delete_many({"user_id": uid})


def _sim_body(lei):
    t = lei["tempo"]["com_carteira"]
    return {"sexo": lei.get("sexo") or "M", "nascimento": (lei.get("nascimento") or "1965-01-01")[:10], "tc_anos": t["tc"] // 12, "tc_meses": t["tc"] % 12,
            "tc_ec_anos": t["tc_ec"] // 12, "tc_ec_meses": t["tc_ec"] % 12, "continua": True, "media_centavos": lei["tempo"].get("media_centavos") or 300000, "categoria": "geral"}


class TestSemPendencia:
    """CNIS digital -> simulacao/documentos: tempo, pendência, fora_do_inss, concomitâncias, ctc_lida=false"""

    def test_upload_cnis(self, ctx):
        with open("/tmp/cnis.pdf", "rb") as f:
            r = ctx["s"].post(f"{API}/upload", files={"file": ("TEST_cnis.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=90)
        assert r.status_code == 200, r.text
        ctx["docs"].append(r.json()["doc_id"])

    def test_documentos_sem_ctc(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor/documentos", timeout=240)
        assert r.status_code == 200, r.text
        o = r.json()
        ctx["lei"] = o
        for k in ("tempo", "fora_do_inss", "concomitancias", "ctc_lida"):
            assert k in o, k
        assert o["ctc_lida"] is False
        assert isinstance(o["fora_do_inss"], list) and len(o["fora_do_inss"]) >= 1, o["fora_do_inss"]
        assert all("aproveitaveis" in f and "ate_ec" in f for f in o["fora_do_inss"])
        assert isinstance(o["concomitancias"], list) and len(o["concomitancias"]) >= 1
        print("fora_do_inss", [(f["vinculo"][:40], f["meses"], f["aproveitaveis"], f["concomitantes"]) for f in o["fora_do_inss"]])
        print("tempo.com_carteira", o["tempo"]["com_carteira"], "pendencia", o["tempo"].get("pendencia"))

    def test_pendencia_meses(self, ctx):
        p = ctx["lei"]["tempo"].get("pendencia")
        assert p and p["meses"] > 0, f"sem pendencia: {p}"
        assert p["tc_antes"] - p["tc_depois"] == p["meses"]
        assert set(p["competencias"]) <= {"04/2020", "06/2020", "04/2024", "05/2024", "06/2024"}, p["competencias"]


class TestSimulacaoCtc:
    """POST /simulacao/consumidor -> r.ctc com meses_necessarios e r.concomitancias"""

    def test_simulacao_ctc(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor", json=_sim_body(ctx["lei"]), timeout=60)
        assert r.status_code == 200, r.text
        o = r.json()
        assert "concomitancias" in o and len(o["concomitancias"]) >= 1
        assert "ctc" in o, list(o.keys())
        assert isinstance(o["ctc"]["regras"], list) and o["ctc"]["meses"] >= 0
        assert all("meses_necessarios" in x for x in o["ctc"]["regras"])
        print("ctc", {k: o["ctc"][k] for k in ("meses", "ate_ec", "melhor_hoje_sem", "melhor_hoje_com")}, o["ctc"]["regras"][:3])


class TestRegrasConferencia:
    """GET /conference/{id}/regras + PDF com seção de regras + 404 de outro usuário"""

    def test_regras(self, ctx):
        r = ctx["s"].get(f"{API}/conference/{ctx['cid']}/regras", timeout=60)
        assert r.status_code == 200, r.text
        o = r.json()
        ra = o.get("regras_analise")
        assert isinstance(ra, list) and ra, o
        for x in ra:
            assert {"regra", "cumpre", "itens"} <= set(x)
            for it in x["itens"]:
                assert {"rotulo", "tem", "precisa", "ok", "pct"} <= set(it), it
        assert isinstance(o.get("inaplicaveis"), list)
        for x in o["inaplicaveis"]:
            assert {"nome", "fundamento", "motivo"} <= set(x), x
        print("regras", [(x["regra"], x["cumpre"]) for x in ra], "inaplic", len(o["inaplicaveis"]))

    def test_regras_404_outro_usuario(self, ctx):
        r = ctx["s"].get(f"{API}/conference/cf_testpdf01/regras", timeout=30)
        assert r.status_code == 404

    def test_regras_sem_auth(self, ctx):
        r = requests.get(f"{API}/conference/{ctx['cid']}/regras", timeout=30)
        assert r.status_code == 401

    def test_pdf_tem_regras(self, ctx):
        r = requests.get(f"{API}/conference/{ctx['cid']}/pdf", params={"token": ctx["tok"]}, timeout=90)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"].startswith("application/pdf")
        from pypdf import PdfReader
        txt = " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
        txt = " ".join(txt.split())
        assert "Regras de aposentadoria: o que foi cumprido" in txt, txt[:1500]
        assert "Regras analisadas e inaplicáveis" in txt


class TestCtcEnviada:
    """Upload kind=ctc, categoria comprovacao, leitura soma o tempo não concomitante"""

    def test_upload_ctc(self, ctx):
        r = ctx["s"].post(f"{API}/upload", files={"file": ("TEST_ctc.pdf", _ctc_pdf(), "application/pdf")}, data={"kind": "ctc"}, timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        ctx["docs"].append(o["doc_id"])
        assert o["kind"] == "ctc", o

    def test_documents_lista_ctc(self, ctx):
        r = ctx["s"].get(f"{API}/documents", timeout=30)
        assert r.status_code == 200
        d = next((x for x in r.json() if x["doc_id"] == ctx["docs"][-1]), None)
        assert d and d["kind"] == "ctc" and d["category"] == "comprovacao", d

    def test_documentos_com_ctc(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor/documentos", timeout=240)
        assert r.status_code == 200, r.text
        o = r.json()
        assert o["ctc_lida"] is True, o.get("ctc_lida")
        assert o["fora_do_inss"] == []
        c = o["tempo"].get("ctc")
        assert c and c["periodos"] and c["meses_certidao"] >= 59, c
        assert c["meses_somados"] > 0, c
        assert o["tempo"]["com_carteira"]["tc"] > ctx["lei"]["tempo"]["com_carteira"]["tc"]
        ctx["lei2"] = o
        print("ctc", c, "tc antes", ctx["lei"]["tempo"]["com_carteira"], "depois", o["tempo"]["com_carteira"])

    def test_simulacao_sem_ctc_quando_lida(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor", json=_sim_body(ctx["lei2"]), timeout=60)
        assert r.status_code == 200
        assert "ctc" not in r.json()

    def test_editar_tempo_com_vinculo_ctc(self, ctx):
        """A lista de vínculos devolvida (com fonte 'ctc') deve poder ser reenviada em /simulacao/consumidor/tempo."""
        vs = [{k: v.get(k) for k in ("empregador", "inicio", "fim", "ultima", "fonte")} for v in ctx["lei2"]["vinculos"]]
        assert any(v["fonte"] == "ctc" for v in vs)
        r = ctx["s"].post(f"{API}/simulacao/consumidor/tempo", json={"vinculos": vs}, timeout=60)
        assert r.status_code == 200, r.text[:400]
