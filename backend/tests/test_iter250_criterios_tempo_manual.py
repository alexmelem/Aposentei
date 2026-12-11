# Iter250: critérios do pedido (criterios.py lista/normalizar, _te_job real com PDFs de texto, PDFs com a seção "Critérios do pedido")
# e upsert do POST /simulacao/consumidor/tempo para quem nunca leu documentos. Só dados TEST_, apagados por id no fim.
import io
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
import criterios as crit  # noqa: E402

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CLEAN = {"users": [], "offices": [], "pedidos": [], "confs": []}


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk_user(tag, role="user"):
    uid = f"TEST_u250{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It250 {tag}", "role": role, "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def pedido(uid, slug):
    pid = "TEST_ped250_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "status": "pago", "paid_at": now(), "created_at": now()})
    CLEAN["pedidos"].append(pid)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for p in CLEAN["pedidos"]:
        db.servico_pedidos.delete_one({"pedido_id": p})
    for c in CLEAN["confs"]:
        db.conferences.delete_one({"conf_id": c})
    for oid in CLEAN["offices"]:
        for c in ("offices", "office_members", "tempo_especial"):
            db[c].delete_many({"office_id": oid})
    for uid in CLEAN["users"]:
        for c in ("simulacoes", "tempo_especial", "notifications", "ai_custos", "acesso_sessoes", "acesso_espaco_log", "ia_consumo"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


# --- criterios.py (unidade)
def test_lista_inclui_docs_e_pedido_na_ordem():
    ids = [i for i, _ in crit.lista({"ppp", "cnis", "rg"}, "tempo_especial")]
    esperado = [i for i, _ in crit.POR_DOC["cnis"] + crit.POR_DOC["ppp"] + crit.POR_PEDIDO["tempo_especial"]]
    assert ids == esperado


def test_normalizar_ausente_vira_nao_verificado():
    cs = crit.lista({"cnis"}, "conferencia")
    out = crit.normalizar(cs, [{"id": "cnis_carencia", "resposta": "Sim, 200 contribuições", "favoravel": True, "base_legal": "art. 25 Lei 8.213"},
                               {"id": "cf_acerto", "resposta": "Não há", "favoravel": False}, "lixo", {"id": "inventado", "resposta": "x"}])
    assert [o["id"] for o in out] == [i for i, _ in cs]
    por = {o["id"]: o for o in out}
    assert por["cnis_carencia"]["favoravel"] is True and por["cnis_carencia"]["base_legal"]
    assert por["cf_acerto"]["favoravel"] is False
    assert por["cnis_vinculos"]["favoravel"] is None and por["cnis_vinculos"]["resposta"].startswith("Não verificado")
    assert crit.normalizar(cs, None)[0]["favoravel"] is None


# --- FIX 2: /tempo sem leitura anterior faz upsert seguro
def test_tempo_manual_upsert_sem_leitura():
    uid, tok = mk_user("man")
    pedido(uid, "simulacao-beneficio")
    r = requests.post(f"{API}/simulacao/consumidor/tempo", headers=H(tok), timeout=30,
                      json={"vinculos": [{"empregador": "TEST_ Empresa X", "inicio": "2000-01-01", "fim": "2009-12-31"}]})
    assert r.status_code == 200, r.text
    assert r.json()["tc"] == 120
    u = requests.get(f"{API}/simulacao/consumidor/ultima", headers=H(tok), timeout=30)
    assert u.status_code == 200, u.text
    le = u.json().get("leitura") or {}
    assert le.get("manual") is True and le.get("divergencias") == [] and le.get("tem_ctps") is False and le.get("guias") == {}
    assert le["tempo"]["cnis"]["tc"] == 120 and le["tempo"]["com_carteira"]["tc"] == 120
    assert le["vinculos"][0]["empregador"] == "TEST_ Empresa X"
    # segunda chamada atualiza o mesmo registro (não duplica)
    r2 = requests.post(f"{API}/simulacao/consumidor/tempo", headers=H(tok), timeout=30,
                       json={"vinculos": [{"empregador": "TEST_ Empresa X", "inicio": "2000-01-01", "fim": "2004-12-31"}]})
    assert r2.status_code == 200 and r2.json()["tc"] == 60
    assert db.simulacoes.count_documents({"user_id": uid}) == 1


# --- PDF de conferência com a seção "Critérios do pedido"
def test_conference_pdf_tem_criterios():
    from pypdf import PdfReader
    uid, tok = mk_user("conf")
    cid = "TEST_conf250_" + uuid.uuid4().hex[:8]
    crs = crit.normalizar(crit.lista({"cnis"}, "conferencia"), [{"id": "cnis_carencia", "resposta": "TEST_ cumprida", "favoravel": True}])
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "status": "pronto", "created_at": now(),
                               "result": {"beneficio": "TEST_", "itens": [{"titulo": "TEST_ item", "status": "ok", "detalhe": "x"}], "criterios": crs}})
    CLEAN["confs"].append(cid)
    r = requests.get(f"{API}/conference/{cid}/pdf", headers=H(tok), timeout=60)
    assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:300]
    txt = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
    assert "Critérios do pedido" in txt and "Não verificado" in txt and "Favorável" in txt
    c = requests.get(f"{API}/credits", headers=H(tok), timeout=30).json()
    got = next(x for x in c["conferences"] if x["conf_id"] == cid)
    assert len(got["result"]["criterios"]) == len(crs)


# --- _te_job real: POST /office/tempo-especial com PDFs de texto TEST_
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


CNIS = ["CNIS - CADASTRO NACIONAL DE INFORMACOES SOCIAIS - EXTRATO PREVIDENCIARIO (TEST_ FICTICIO)", "Nome: TEST_ JOAO DA SILVA  CPF 000.000.000-00  Nascimento 10/05/1970  Sexo M",
        "Seq 1  NIT 123  Empregador: TEST_ METALURGICA ALFA LTDA  Inicio 01/03/1990  Fim 31/12/2005  Ultima remuneracao 12/2005",
        "Seq 2  Empregador: TEST_ QUIMICA BETA SA  Inicio 01/02/2006  Fim 30/06/2020  Ultima remuneracao 06/2020",
        "Remuneracoes: 01/2000 2.500,00; 02/2000 2.500,00; 01/2010 4.000,00; 01/2019 5.500,00", "Indicadores: nenhum"]
CTPS = ["CARTEIRA DE TRABALHO E PREVIDENCIA SOCIAL - CONTRATO DE TRABALHO (TEST_ FICTICIO)", "Empregador: TEST_ METALURGICA ALFA LTDA  CNPJ 00.000.000/0001-00",
        "Cargo: Soldador  Admissao 01/03/1990  Saida 31/12/2005", "Empregador: TEST_ QUIMICA BETA SA  Cargo: Operador de processos quimicos  Admissao 01/02/2006  Saida 30/06/2020",
        "Anotacoes: alteracao salarial 01/1995; ferias 1996, 1997", "Assinatura do empregador presente"]
PPP = ["PERFIL PROFISSIOGRAFICO PREVIDENCIARIO - PPP (TEST_ FICTICIO)", "Empresa: TEST_ METALURGICA ALFA LTDA  Trabalhador: TEST_ JOAO DA SILVA",
       "Periodo 01/03/1990 a 31/12/2005  Setor: Caldeiraria  Cargo: Soldador  CBO 7243-15", "Profissiografia: solda eletrica continua durante toda a jornada, habitual e permanente",
       "Fator de risco: Ruido  Intensidade 92 dB(A)  Tecnica: NHO-01 Fundacentro  EPI eficaz: S  CA 12345", "Fumos metalicos: manganes 0,5 mg/m3",
       "Responsavel pelos registros ambientais: TEST_ Eng. Fulano CREA 0000 de 01/03/1990 a 31/12/2005", "Codigo GFIP: 04  Assinado pelo representante legal em 10/01/2021"]


def test_te_office_job_real_criterios():
    uid, tok = mk_user("teoff", role="admin")  # conta interna: isento (sem cobrança)
    oid = "TEST_off250_" + uuid.uuid4().hex[:6]
    db.offices.insert_one({"office_id": oid, "name": "TEST_ esc 250", "kind": "escritorio", "owner_user_id": uid, "active": True, "created_at": now()})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now()})
    CLEAN["offices"].append(oid)
    files = [("cnis", ("TEST_cnis.pdf", _pdf(CNIS), "application/pdf")), ("ctps", ("TEST_ctps.pdf", _pdf(CTPS), "application/pdf")),
             ("ppp", ("TEST_ppp.pdf", _pdf(PPP), "application/pdf"))]
    r = requests.post(f"{API}/office/tempo-especial", headers=H(tok), files=files, timeout=60)
    assert r.status_code == 202, r.text
    tid = r.json()["te_id"]
    o = {}
    for _ in range(60):
        time.sleep(5)
        o = db.tempo_especial.find_one({"te_id": tid}, {"_id": 0}) or {}
        if o.get("status") != "processando":
            break
    assert o.get("status") == "pronto", o
    crs = o["resultado"]["criterios"]
    esperado = [i for i, _ in crit.POR_DOC["cnis"] + crit.POR_DOC["ctps"] + crit.POR_DOC["ppp"] + crit.POR_PEDIDO["tempo_especial"]]
    assert [c["id"] for c in crs] == esperado
    for c in crs:
        assert c["resposta"] and c["favoravel"] in (True, False, None) and "criterio" in c
    nv = sum(1 for c in crs if c["favoravel"] is None)
    print(f"criterios={len(crs)} fav={sum(1 for c in crs if c['favoravel'] is True)} desf={sum(1 for c in crs if c['favoravel'] is False)} nv={nv}")
    assert nv < len(crs) / 2, "IA deixou a maioria dos critérios sem resposta"
    g = requests.get(f"{API}/office/tempo-especial/{tid}", headers=H(tok), timeout=30)
    if g.status_code == 200:
        assert len((g.json().get("resultado") or {}).get("criterios") or []) == len(esperado)
    p = requests.get(f"{API}/office/tempo-especial/{tid}/pdf", headers=H(tok), timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = " ".join(x.extract_text() or "" for x in PdfReader(io.BytesIO(p.content)).pages)
    assert "CRITÉRIOS DO PEDIDO" in txt
