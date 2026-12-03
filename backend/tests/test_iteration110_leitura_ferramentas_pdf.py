# Iteração 110: leitura automática (IA), resultado no caso (versão + cobrança), PDF da entrega, marca e feriados locais
import io
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ESTADOS = {"ok", "falha", "impedido", "nao_verificavel"}
CREATED = {"users": [], "offices": [], "cases": []}


def _signup(tag):
    email = f"test_i110_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST {tag}",
                                                        "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    tok = r.json()["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    requests.post(f"{BASE}/api/me/private-ack", headers=h, timeout=30)
    uid = DB.users.find_one({"email": email}, {"user_id": 1})["user_id"]
    CREATED["users"].append(uid)
    return email, h, uid


def _office(h, name, kind):
    r = requests.post(f"{BASE}/api/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    CREATED["offices"].append(oid)
    return oid


def _case(h, oid):
    r = requests.post(f"{BASE}/api/office/cases", headers={**h, "X-Office-Id": oid}, json={"title": "TEST_caso i110"}, timeout=30)
    assert r.status_code == 200, r.text
    cid = r.json().get("case_id")
    CREATED["cases"].append(cid)
    return cid


def _cnis_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    linhas = ["INSTITUTO NACIONAL DO SEGURO SOCIAL", "CNIS - Cadastro Nacional de Informacoes Sociais", "Extrato Previdenciario",
              "Identificacao do Filiado", "NIT: 123.45678.90-1   CPF: 529.982.247-25   Nome: MARIA TESTE DA SILVA",
              "Data de nascimento: 10/05/1968   Nome da mae: ANA TESTE DA SILVA",
              "Relacoes Previdenciarias", "Seq. 1  NIT 123.45678.90-1  Codigo Emp. 12.345.678/0001-90  Origem do Vinculo: METALURGICA TESTE LTDA",
              "Tipo Filiado no Vinculo: Empregado  Data Inicio: 01/03/1990  Data Fim: 31/12/2005  Ult. Remun.: 12/2005  Indicadores: IEAN",
              "Remuneracoes: 01/1990 1.200,00  02/1990 1.200,00  03/1990 1.250,00",
              "Seq. 2  Codigo Emp. 98.765.432/0001-10  Origem do Vinculo: COMERCIO EXEMPLO SA  Data Inicio: 01/02/2006  Data Fim: sem data fim",
              "Indicadores: PEXT  PREM-EXT", "Contribuinte individual: competencias 01/2015 a 12/2018 recolhidas em GPS",
              "Legenda dos indicadores: IEAN - exposicao a agente nocivo; PEXT - pendencia de vinculo extemporaneo"]
    y = 800
    for ln in linhas:
        c.drawString(40, y, ln)
        y -= 18
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def env():
    ea, ha, ua = _signup("esc")
    oa = _office(ha, "TEST_Escritorio i110", "escritorio")
    ca = _case(ha, oa)
    eb, hb, ub = _signup("emp")
    ob = _office(hb, "TEST_Empresa i110", "empresa")
    cb = _case(hb, ob)
    # apoio no escritório A (inserido direto: membro do TEST office)
    ec, hc, uc = _signup("apoio")
    DB.office_members.insert_one({"office_id": oa, "user_id": uc, "email": ec, "role": "apoio", "status": "ativo", "created_at": datetime.now(timezone.utc)})
    # escritório D sem saldo (do mesmo usuário A)
    od = _office(ha, "TEST_SemSaldo i110", "escritorio")
    cd = _case(ha, od)
    DB.credit_grants.update_many({"office_id": od}, {"$set": {"quantidade": 0}})
    yield {"ha": {**ha, "X-Office-Id": oa}, "oa": oa, "ca": ca, "hb": {**hb, "X-Office-Id": ob}, "ob": ob, "cb": cb,
           "hc": {**hc, "X-Office-Id": oa}, "hd": {**ha, "X-Office-Id": od}, "cd": cd, "state": {}}
    # limpeza por id
    for coll in DB.list_collection_names():
        if coll == "audit_log":
            continue
        for f in ([{"case_id": c} for c in CREATED["cases"]] + [{"office_id": o} for o in CREATED["offices"]] + [{"user_id": u} for u in CREATED["users"]]):
            DB[coll].delete_many(f)


# ---- Leitura automática (IA)
class TestLeituraIA:
    def test_cnis_pdf_sugestoes(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("cnis.pdf", _cnis_pdf(), "application/pdf")},
                          data={"documento": "CNIS"}, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        print("natureza", d["natureza"], "teto", d["teto_confianca"], "sugeridos", d["sugeridos"])
        assert len(d["sugestoes"]) == 48
        teto = float(d["teto_confianca"])
        for cod, s in d["sugestoes"].items():
            assert s["estado"] in ESTADOS
            assert float(s["confianca"]) <= teto
            if s["estado"] != "nao_verificavel":
                assert s["ancora"]
        env["state"]["leituras"] = d["sugestoes"]

    def test_ppp_pontos_58(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("ppp.pdf", _cnis_pdf(), "application/pdf")},
                          data={"documento": "PPP_FORMAL+PPP_CONTEUDO"}, timeout=120)
        assert r.status_code == 200, r.text
        assert len(r.json()["sugestoes"]) == 58

    def test_arquivo_invalido(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("x.txt", b"hello world", "text/plain")},
                          data={"documento": "CNIS"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "arquivo_invalido"

    def test_documento_invalido(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("c.pdf", _cnis_pdf(), "application/pdf")},
                          data={"documento": "RG"}, timeout=30)
        assert r.status_code == 422

    def test_apoio_403(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["hc"], files={"file": ("c.pdf", _cnis_pdf(), "application/pdf")},
                          data={"documento": "CNIS"}, timeout=30)
        assert r.status_code == 403


# ---- Resultado no caso (versão + cobrança)
class TestFerramentas:
    def test_grava_e_cobra_uma_vez(self, env):
        lt = env["state"].get("leituras") or {"CN-01": {"estado": "ok", "ancora": "NIT: 123", "confianca": "0.9"}}
        bal0 = requests.get(f"{BASE}/api/office/creditos", headers=env["ha"], timeout=30)
        r1 = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "leitura_cnis", "entrada": {"leituras": lt}}, timeout=30)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        print("cob1", d1["cobranca"], "saldo endpoint", bal0.status_code)
        assert d1["cobranca"]["ja_cobrado_no_caso"] is False and d1["cobranca"]["creditos"] > 0
        assert d1["resultado"]["total"] == 48
        r2 = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "leitura_cnis", "entrada": {"leituras": lt}}, timeout=30)
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["versao"]["version"] == d1["versao"]["version"] + 1
        assert d2["cobranca"] == {"servico": "leitura-cnis", "creditos": 0, "ja_cobrado_no_caso": True}
        env["state"]["vid"] = d2["versao"]["version_id"]

    def test_resultado_recalculado_no_servidor(self, env):
        # estado sem âncora deve virar nao_verificavel, e 'resultado' enviado pelo cliente é ignorado
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"],
                          json={"ferramenta": "leitura_cnis", "entrada": {"leituras": {"CN-01": {"estado": "ok", "ancora": ""}}}, "resultado": {"fake": 1}}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["resultado"]["estados"].get("CN-01") in ("nao_verificavel", None) or "CN-01" in r.json()["resultado"]["nulos"]

    def test_ferramenta_invalida(self, env):
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "xpto", "entrada": {}}, timeout=30)
        assert r.status_code == 422

    def test_guia_empresa_em_escritorio_403(self, env):
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "guia_empresa", "entrada": {"respostas": {}}}, timeout=30)
        assert r.status_code == 403 and r.json()["detail"] == "so_perfil_empresa"

    def test_saldo_insuficiente_402(self, env):
        r = requests.post(f"{BASE}/api/office/cases/{env['cd']}/ferramentas", headers=env["hd"], json={"ferramenta": "leitura_cnis", "entrada": {"leituras": {}}}, timeout=30)
        assert r.status_code == 402, r.text

    def test_ppp_analise_e_prova(self, env):
        per = [{"inicio": "2000-01-01", "fim": "2005-12-31", "funcoes": ["soldador"], "agentes": [{"nome": "ruido", "especificacao": "90 dB"}]}]
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "ppp_analise", "entrada": {"periodos": per}}, timeout=30)
        print("ppp_analise", r.status_code, r.text[:300])
        assert r.status_code == 200
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"],
                          json={"ferramenta": "prova_substituta", "entrada": {"periodos": [{"inicio": "1990-01-01", "fim": "1995-01-01", "tem_ppp": False}]}}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["cobranca"]["ja_cobrado_no_caso"] is True  # mesmo serviço leitura-cnis-ppp
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "ppp_analise", "entrada": {}}, timeout=30)
        assert r.status_code == 422

    def test_verify_ok(self, env):
        r = requests.get(f"{BASE}/api/office/cases/{env['ca']}/verify", headers=env["ha"], timeout=30)
        assert r.status_code == 200 and r.json().get("ok") is True, r.text


# ---- Perfil empresa
class TestEmpresa:
    def test_guia_e_auditoria(self, env):
        g = requests.get(f"{BASE}/api/office/empresa/guia", headers=env["hb"], timeout=30)
        telas = g.json() if isinstance(g.json(), list) else (g.json().get("telas") or [])
        resp = {t["id"]: "Sim" for t in telas[:2]} if telas else {}
        r = requests.post(f"{BASE}/api/office/cases/{env['cb']}/ferramentas", headers=env["hb"], json={"ferramenta": "guia_empresa", "entrada": {"respostas": resp}}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["resultado"]["itens"]
        env["state"]["vid_emp"] = r.json()["versao"]["version_id"]
        r = requests.post(f"{BASE}/api/office/cases/{env['cb']}/ferramentas", headers=env["hb"], json={"ferramenta": "auditoria_empresa", "entrada": {"estados": {}, "funcoes": ["a"]}}, timeout=30)
        print("auditoria", r.status_code, r.text[:200])
        assert r.status_code == 200

    def test_leitura_cnis_em_empresa_403(self, env):
        r = requests.post(f"{BASE}/api/office/cases/{env['cb']}/ferramentas", headers=env["hb"], json={"ferramenta": "leitura_cnis", "entrada": {"leituras": {}}}, timeout=30)
        assert r.status_code == 403 and r.json()["detail"] == "servico_de_beneficio_do_trabalhador"


# ---- PDF da entrega
class TestPdf:
    def test_pdf_link_e_download(self, env):
        r = requests.post(f"{BASE}/api/office/versions/{env['state']['vid']}/pdf-link", headers=env["ha"], timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        p = requests.get(f"{BASE}{url}", timeout=60)
        assert p.status_code == 200, p.text[:200]
        assert p.headers["content-type"].startswith("application/pdf") and "attachment" in p.headers.get("content-disposition", "")
        assert p.content[:4] == b"%PDF"
        print("pdf", len(p.content), p.headers.get("content-disposition"))
        from pypdf import PdfReader
        txt = "".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages)
        assert "TEST_Escritorio i110" in txt

    def test_pdf_empresa(self, env):
        r = requests.post(f"{BASE}/api/office/versions/{env['state']['vid_emp']}/pdf-link", headers=env["hb"], timeout=30)
        assert r.status_code == 200
        p = requests.get(f"{BASE}{r.json()['url']}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"

    def test_ticket_invalido(self):
        assert requests.get(f"{BASE}/api/office/pdf/abc.def.ghi", timeout=30).status_code == 403

    def test_versao_de_outro_escritorio_404(self, env):
        r = requests.post(f"{BASE}/api/office/versions/{env['state']['vid']}/pdf-link", headers=env["hb"], timeout=30)
        assert r.status_code == 404


# ---- Marca
class TestMarca:
    def test_marca_get_set_logo(self, env):
        g = requests.get(f"{BASE}/api/office/marca", headers=env["ha"], timeout=30)
        assert g.status_code == 200 and g.json()["ativa"] is False
        assert requests.post(f"{BASE}/api/office/marca", headers=env["ha"], json={"cor": "#123ABC"}, timeout=30).status_code == 200
        assert requests.post(f"{BASE}/api/office/marca", headers=env["ha"], json={"cor": "red"}, timeout=30).status_code == 422
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8ffff3f0005fe02fea7d6a4a30000000049454e44ae426082")
        lg = requests.post(f"{BASE}/api/office/marca/logo", headers=env["ha"], files={"file": ("l.png", png, "image/png")}, timeout=30)
        assert lg.status_code == 200, lg.text
        g = requests.get(f"{BASE}/api/office/marca", headers=env["ha"], timeout=30).json()
        assert g["cor"] == "#123ABC" and g["tem_logo"] is True and g["ativa"] is False
        assert requests.post(f"{BASE}/api/office/marca/logo", headers=env["ha"], files={"file": ("l.txt", b"abc", "text/plain")}, timeout=30).status_code == 400

    def test_marca_nao_proprietario(self, env):
        assert requests.post(f"{BASE}/api/office/marca", headers=env["hc"], json={"cor": "#000000"}, timeout=30).status_code == 403


# ---- Feriados locais (admin)
class TestFeriados:
    @pytest.fixture(scope="class")
    def admin(self):
        r = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
        if r.status_code != 200:
            pytest.skip("admin login falhou")
        return {"Authorization": f"Bearer {r.json()['session_token']}"}

    def test_listar_sp(self, admin):
        r = requests.get(f"{BASE}/api/admin/normas/feriados?uf=SP", headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        escopos = {i["escopo"] for i in d["itens"]}
        print("SP itens", len(d["itens"]), "ufs", len(d["ufs"]), "capitais", len(d["capitais"]), "pendentes", d["pendentes"], "sem_carga", d["sem_carga"][:3])
        assert {"estadual", "municipal"} <= escopos
        assert all(i.get("fonte") for i in d["itens"])
        assert len(d["capitais"]) + len(d["sem_carga"]) == 27  # DF e Campo Grande ficam em sem_carga com motivo
        assert len(d["ufs"]) == 27, f"UFs com carga estadual: {len(d['ufs'])} (MT ausente e sem registro em sem_carga)"

    def test_nao_admin_bloqueado(self, env):
        assert requests.get(f"{BASE}/api/admin/normas/feriados", headers=env["ha"], timeout=30).status_code in (401, 403)

    def test_conferir_e_reverter(self, admin):
        before = list(DB.feriados.find({"uf": "AC", "escopo": "estadual", "conferencia": "pendente"}, {"_id": 1}))
        r = requests.post(f"{BASE}/api/admin/normas/feriados/conferir", headers=admin, json={"uf": "AC"}, timeout=30)
        assert r.status_code == 200 and r.json()["conferidos"] == len(before), r.text
        if before:
            assert DB.feriados.find_one({"_id": before[0]["_id"]})["conferencia"] == "conferido"
        # reverte só os que este teste mudou
        DB.feriados.update_many({"_id": {"$in": [b["_id"] for b in before]}}, {"$set": {"conferencia": "pendente"}, "$unset": {"conferido_por": "", "conferido_em": ""}})
