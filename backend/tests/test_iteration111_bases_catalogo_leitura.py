# Iteração 111: retest do iteration_110 (logo, leitura IA, feriados) + carga das bases, catálogo contábil 11/17, PPP/agentes, rotas de prova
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
CREATED = {"users": [], "offices": [], "cases": []}
BLOQUEADOS = ["peca-judicial-recurso"]


def _signup(tag):
    email = f"test_i111_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST {tag}",
                                                        "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/api/me/private-ack", headers=h, timeout=30)
    CREATED["users"].append(DB.users.find_one({"email": email}, {"user_id": 1})["user_id"])
    return email, h


def _office(h, name, kind):
    r = requests.post(f"{BASE}/api/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    CREATED["offices"].append(oid)
    return oid


def _case(h, oid):
    r = requests.post(f"{BASE}/api/office/cases", headers={**h, "X-Office-Id": oid}, json={"title": "TEST_caso i111"}, timeout=30)
    assert r.status_code == 200, r.text
    CREATED["cases"].append(r.json()["case_id"])
    return r.json()["case_id"]


def _cnis_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for ln in ["INSTITUTO NACIONAL DO SEGURO SOCIAL", "CNIS - Cadastro Nacional de Informacoes Sociais - Extrato Previdenciario",
               "NIT: 123.45678.90-1   CPF: 529.982.247-25   Nome: MARIA TESTE DA SILVA", "Data de nascimento: 10/05/1968   Nome da mae: ANA TESTE",
               "Seq. 1  Codigo Emp. 12.345.678/0001-90  Origem do Vinculo: METALURGICA TESTE LTDA  Data Inicio: 01/03/1990  Data Fim: 31/12/2005",
               "Remuneracoes: 01/1990 1.200,00  02/1990 1.200,00", "Seq. 2 Origem: COMERCIO EXEMPLO SA Data Inicio: 01/02/2006 Indicadores: PEXT",
               "Legenda: IEAN - exposicao a agente nocivo; PEXT - pendencia de vinculo extemporaneo"] * 2:
        c.drawString(30, y, ln)
        y -= 18
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def env():
    ea, ha = _signup("esc")
    oa = _office(ha, "TEST_Escritorio i111", "escritorio")
    ca = _case(ha, oa)
    ec, hc = _signup("cont")
    oc = _office(hc, "TEST_Contabil i111", "contabil")
    yield {"ha": {**ha, "X-Office-Id": oa}, "oa": oa, "ca": ca, "hc": {**hc, "X-Office-Id": oc}, "oc": oc, "h_plain": ha, "state": {}}
    for coll in DB.list_collection_names():
        if coll == "audit_log":
            continue
        for f in ([{"case_id": c} for c in CREATED["cases"]] + [{"office_id": o} for o in CREATED["offices"]] + [{"user_id": u} for u in CREATED["users"]]):
            DB[coll].delete_many(f)


@pytest.fixture(scope="module")
def admin():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# ---- Bases (verificação da carga)
class TestBases:
    def test_verificacao(self, admin):
        r = requests.get(f"{BASE}/api/admin/bases/verificacao", headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        esperado = [9, 15, 6, 48, 30, 28, 106, 21, 24, 18, 23, 13, 7, 17]
        assert [x["esperado"] for x in d["verificacao"]] == esperado
        assert all(x["confere"] for x in d["verificacao"]), d["verificacao"]
        print("a_preencher", d["a_preencher"], "ultima", d["ultima_carga"])
        abas = set(d["a_preencher"].keys())
        exp = {"03_protocolo_cnis", "04_protocolo_ppp", "05_protocolo_pagamento", "06_protocolo_exposicao", "07_protocolo_auto_infracao",
               "08_dicionario_siglas", "12_catalogo_contabil", "13_base_normativa_limites"}
        assert abas == exp, abas

    def test_verificacao_nao_admin(self, env):
        assert requests.get(f"{BASE}/api/admin/bases/verificacao", headers=env["h_plain"], timeout=30).status_code in (401, 403)


# ---- Catálogo
class TestCatalogo:
    def test_contabil_11_4_grupos(self, env):
        r = requests.get(f"{BASE}/api/catalogo?perfil=contabil", headers=env["h_plain"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert len(d["itens"]) == 11
        assert [(g["grupo"], len(g["itens"])) for g in d["grupos"]] == [("Folha e contribuição", 4), ("Risco e passivo", 3), ("Auto de infração", 3), ("Tempo especial", 1)]
        assert not any(x.get("nivel") == "bloqueado" for x in d["itens"])
        txt = str(d).lower()
        assert "mapa técnico" not in txt and "mapa tecnico" not in txt, [x["nome"] for x in d["itens"]]
        assert not any(k.startswith("preco") for x in d["itens"] for k in x)

    def test_escritorio_grupos(self, env):
        d = requests.get(f"{BASE}/api/catalogo?perfil=escritorio", headers=env["h_plain"], timeout=30).json()
        assert [len(g["itens"]) for g in d["grupos"]] == [4, 3, 6, 2]

    def test_consume_bloqueado_403(self, env):
        r = requests.post(f"{BASE}/api/office/billing/consume", headers=env["hc"], json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "peca-judicial-recurso"}, timeout=30)
        assert r.status_code == 403, r.text

    def test_consume_habilitado_debita_2(self, env):
        r = requests.post(f"{BASE}/api/office/billing/consume", headers=env["hc"], json={"key": f"TEST_{uuid.uuid4().hex}", "servico": "conferencia-evento-folha"}, timeout=30)
        print("consume", r.status_code, r.text[:300])
        assert r.status_code == 200, r.text
        assert "2" in str(r.json())


# ---- PPP / agentes / rotas de prova
class TestPppProva:
    @pytest.mark.parametrize("nome", ["Solventes", "solvente"])
    def test_falta_especificacao(self, env, nome):
        per = [{"inicio": "2000-01-01", "fim": "2005-12-31", "funcoes": ["pintor"], "agentes": [{"nome": nome}]}]
        r = requests.post(f"{BASE}/api/office/ppp/analise", headers=env["ha"], json={"periodos": per}, timeout=30)
        assert r.status_code == 200, r.text
        assert "falta_especificacao" in str(r.json()), r.text[:500]

    def test_agente_fora_422(self, env):
        per = [{"inicio": "2000-01-01", "fim": "2005-12-31", "funcoes": ["x"], "agentes": [{"nome": "poeira de estrelas"}]}]
        r = requests.post(f"{BASE}/api/office/ppp/analise", headers=env["ha"], json={"periodos": per}, timeout=30)
        assert r.status_code == 422, r.text

    def test_prova_7_rotas(self, env):
        r = requests.post(f"{BASE}/api/office/prova-substituta", headers=env["ha"], json={"periodos": [{"inicio": "1990-01-01", "fim": "1995-01-01", "tem_ppp": False}]}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        print("prova", str(d)[:600])
        s = str(d)
        assert all(f"RP-0{i}" in s for i in range(1, 8))
        assert "limite" in s


# ---- Leitura IA (retest i110)
class TestLeituraIA:
    def test_pdf_flags(self, env):
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("cnis.pdf", _cnis_pdf(), "application/pdf")}, data={"documento": "CNIS"}, timeout=180)
        assert r.status_code == 200, r.text
        d = r.json()
        print("pdf", d["sugeridos"], d["sem_sugestao"], d["resposta_invalida"], d["calibracao_pendente"], d["qualidade_foto"])
        assert {"sem_sugestao", "resposta_invalida", "calibracao_pendente", "qualidade_foto"} <= set(d)
        assert d["calibracao_pendente"] == 48 and d["qualidade_foto"] is None
        env["state"]["leituras"] = d["sugestoes"]

    def test_imagem_qualidade_ppp(self, env):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (400, 300), (20, 20, 20)).save(buf, "PNG")  # escura, pequena, sem contraste
        r = requests.post(f"{BASE}/api/office/leitura/ia", headers=env["ha"], files={"file": ("f.png", buf.getvalue(), "image/png")},
                          data={"documento": "PPP_FORMAL+PPP_CONTEUDO"}, timeout=180)
        assert r.status_code == 200, r.text
        d = r.json()
        q = d["qualidade_foto"]
        print("img", q, d["calibracao_pendente"], d["sem_sugestao"])
        assert q["medida"] is True and q["baixa"] is True and len(q["dicas"]) >= 2
        assert d["calibracao_pendente"] == 58 and d["aguardando_calibracao"] is True and d["sugestoes"] == {}  # sem calibração: recusa sem inferir


# ---- Marca / logo (retest i110)
class TestLogo:
    def test_logo_invalida_400(self, env):
        r = requests.post(f"{BASE}/api/office/marca/logo", headers=env["ha"], files={"file": ("l.png", b"\x89PNG\r\n\x1a\nlixo", "image/png")}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "logo_invalida", r.text

    def test_pdf_com_logo_quebrada_nao_cai(self, env):
        lt = env["state"].get("leituras") or {"CN-01": {"estado": "ok", "ancora": "NIT", "confianca": "0.5"}}
        r = requests.post(f"{BASE}/api/office/cases/{env['ca']}/ferramentas", headers=env["ha"], json={"ferramenta": "leitura_cnis", "entrada": {"leituras": lt}}, timeout=30)
        assert r.status_code == 200, r.text
        vid = r.json()["versao"]["version_id"]
        DB.subscriptions.insert_one({"office_id": env["oa"], "marca_propria": True, "status": "ativa", "created_at": datetime.now(timezone.utc)})
        DB.offices.update_one({"office_id": env["oa"]}, {"$set": {"brand_logo_path": "aposentei/office_logos/inexistente/zz", "brand_color": "#123ABC"}})
        u = requests.post(f"{BASE}/api/office/versions/{vid}/pdf-link", headers=env["ha"], timeout=30).json()["url"]
        p = requests.get(f"{BASE}{u}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:200]

    def test_gerar_pdf_logo_truncada_unit(self):
        import sys
        sys.path.insert(0, "/app/backend")
        import entrega_pdf
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (200, 100), (200, 10, 10)).save(buf, "PNG")
        trunc = buf.getvalue()[:60]  # cabeçalho válido, corpo truncado
        pdf = entrega_pdf.gerar("TEST", "Titulo", "Aviso", [("Bloco", ["linha"])], {}, logo=trunc, cor="#123ABC")
        assert pdf[:4] == b"%PDF"


# ---- Feriados (retest i110)
class TestFeriados:
    def test_mt_e_sem_carga(self, admin):
        d = requests.get(f"{BASE}/api/admin/normas/feriados", headers=admin, timeout=30).json()
        sc = d["sem_carga"]
        print("sem_carga", sc)
        txt = str(sc)
        assert "MT" in txt and "MG" in txt
        assert "Cuiabá" in d["capitais"] or "MT" in d["ufs"]

    def test_conferir_ano(self, admin):
        before = list(DB.feriados.find({"uf": "AC", "escopo": "estadual", "conferencia": "pendente", "data": {"$regex": "^2027-"}}, {"_id": 1}))
        r = requests.post(f"{BASE}/api/admin/normas/feriados/conferir", headers=admin, json={"uf": "AC", "ano": 2027}, timeout=30)
        assert r.status_code == 200 and r.json()["conferidos"] == len(before), r.text
        DB.feriados.update_many({"_id": {"$in": [b["_id"] for b in before]}}, {"$set": {"conferencia": "pendente"}, "$unset": {"conferido_por": "", "conferido_em": ""}})
        assert requests.post(f"{BASE}/api/admin/normas/feriados/conferir", headers=admin, json={"uf": "AC", "ano": 1800}, timeout=30).status_code == 422
