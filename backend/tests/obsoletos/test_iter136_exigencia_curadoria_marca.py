"""Iter136: resposta à exigência (cliente e escritório), curadoria de atos/teses (propostas) e white label (marca própria no PDF).
Pré-requisito: python ui_setup_iter134.py setup (gera /tmp/it133_ui.json com recurso guiado do cliente). IA real.
Limpa só os ids criados aqui; base_aprovacoes: apaga só os códigos decididos aqui. Rode com -n 0."""
import io
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

S = json.load(open("/tmp/it133_ui.json"))
EST = {}
CRIADOS = {"docs": [], "pecas": [], "versions": [], "decisoes": [], "sub": None}
TEXTO = "O INSS pede a CTPS com todos os vínculos e o PPP da empresa X, prazo de 30 dias"


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for p in CRIADOS["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    for v in CRIADOS["versions"]:
        DB.artifact_versions.delete_one({"version_id": v})
        DB.deliveries.delete_many({"version_id": v})
    for t, c in CRIADOS["decisoes"]:
        DB.base_aprovacoes.delete_one({"tipo": t, "codigo": c})
    if CRIADOS["sub"] == "created":
        DB.subscriptions.delete_one({"office_id": S["office_id"]})
    elif CRIADOS["sub"] is not None:
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"marca_propria": CRIADOS["sub"]}})


@pytest.fixture(scope="module")
def cli():
    return login(S["email"], "TEST_senha123")


@pytest.fixture(scope="module")
def esc():
    return login(S["o_email"], "TEST_senha123")


@pytest.fixture(scope="module")
def adm():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


def _pdf_carta():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 800
    for ln in ["INSTITUTO NACIONAL DO SEGURO SOCIAL", "CARTA DE EXIGENCIA", "Processo de recurso n. 44233.123456/2026-11",
               "Para dar andamento ao recurso, apresente no prazo de 30 (trinta) dias:", "1) Certidao de casamento atualizada;",
               "2) Declaracao do sindicato dos trabalhadores rurais.", "O nao cumprimento implicara o arquivamento do processo."]:
        c.drawString(60, y, ln)
        y -= 22
    c.save()
    return b.getvalue()


# --- Exigência do cliente
class TestExigenciaCliente:
    def test_antes_de_emitir_409(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", data={"texto": TEXTO}, headers=cli, timeout=60)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "EX-06"

    def test_emitir(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/validar", json={"nome": "TEST_ It133 UI c", "aceite": True}, headers=cli, timeout=60)
        assert r.status_code == 200, r.text

    def test_sem_texto_nem_arquivo_422(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", data={"texto": "  "}, headers=cli, timeout=60)
        assert r.status_code == 422, r.text
        assert r.json()["detail"]["codigo"] == "EX-01"

    def test_texto_200(self, cli):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"  # CTPS já enviada -> ja_enviado=true; PPP não
        DB.documents.insert_one({"doc_id": did, "user_id": S["uid"], "kind": "ctps", "filename": "TEST_ctps.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        CRIADOS["docs"].append(did)
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", data={"texto": TEXTO}, headers=cli, timeout=150)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["ex1"] = d
        print(json.dumps(d, ensure_ascii=False)[:1500])
        assert d["resumo"] and d["prazo_dias"] == 30
        assert d["resposta"].startswith("Eu, TEST_ It133 UI c"), d["resposta"][:80]
        assert len(d["passos"]) == 7
        tipos = {x["tipo"]: x["ja_enviado"] for x in d["itens"]}
        assert "ctps" in tipos and "ppp" in tipos, tipos
        assert tipos["ctps"] is True and tipos["ppp"] is False

    def test_arquivo_pdf_200(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", files={"file": ("TEST_carta.pdf", _pdf_carta(), "application/pdf")}, headers=cli, timeout=150)
        assert r.status_code == 200, r.text
        d = r.json()
        print(json.dumps(d, ensure_ascii=False)[:1200])
        assert d["origem"] == "arquivo" and len(d["itens"]) >= 2 and d["prazo_dias"] == 30
        assert "44233" in (d.get("numero_processo") or "") or "44233" in d["resposta"]

    def test_arquivo_imagem_200(self, cli):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (900, 400), "white")
        dr = ImageDraw.Draw(im)
        for i, ln in enumerate(["INSS - EXIGENCIA", "Apresente em 15 dias:", "1) Laudo medico atualizado", "2) Comprovante de residencia"]):
            dr.text((30, 30 + i * 60), ln, fill="black")
        im = im.resize((1800, 800))
        b = io.BytesIO()
        im.save(b, "PNG")
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", files={"file": ("TEST_print.png", b.getvalue(), "image/png")}, headers=cli, timeout=150)
        print(r.status_code, r.text[:800])
        assert r.status_code == 200, r.text

    def test_persistida_em_get_pecas(self, cli):
        r = requests.get(f"{BASE}/pecas", headers=cli, timeout=30)
        assert r.status_code == 200
        rows = r.json() if isinstance(r.json(), list) else r.json().get("pecas") or r.json().get("itens")
        p = next(x for x in rows if x["peca_id"] == S["peca_id"])
        ids = [x["id"] for x in p.get("exigencias") or []]
        assert EST["ex1"]["id"] in ids, ids


# --- Exigência do escritório
class TestExigenciaEscritorio:
    def test_peca_escritorio_profissional(self, esc):
        base = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "exigencias": 0})
        pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"
        DB.pecas.insert_one({**base, "peca_id": pid, "user_id": S["o_uid"], "office_id": S["office_id"], "case_id": S["case_id"], "validada": True})
        CRIADOS["pecas"].append(pid)
        EST["opid"] = pid
        r = requests.post(f"{BASE}/office/pecas/{pid}/exigencia", data={"texto": TEXTO}, headers={**esc, "X-Office-Id": S["office_id"]}, timeout=150)
        assert r.status_code == 200, r.text
        d = r.json()
        print(json.dumps(d, ensure_ascii=False)[:1200])
        assert "por seu(sua) representante TEST_ Escritorio 133 UI" in d["resposta"]
        txt = " ".join(d["passos"])
        assert "procuração" in txt and "Central de Serviços" in txt
        assert all(x["ja_enviado"] is False for x in d["itens"])

    def test_peca_outro_escritorio_404(self, esc):
        base = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "exigencias": 0})
        pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"
        DB.pecas.insert_one({**base, "peca_id": pid, "user_id": "TEST_outro", "office_id": "TEST_of_outro", "case_id": "TEST_cs_outro", "validada": True})
        CRIADOS["pecas"].append(pid)
        r = requests.post(f"{BASE}/office/pecas/{pid}/exigencia", data={"texto": TEXTO}, headers={**esc, "X-Office-Id": "TEST_of_outro"}, timeout=60)
        assert r.status_code == 404, r.text

    def test_cliente_nao_usa_peca_do_escritorio(self, cli):
        r = requests.post(f"{BASE}/pecas/{EST['opid']}/exigencia", data={"texto": TEXTO}, headers=cli, timeout=60)
        assert r.status_code == 404


# --- Curadoria (propostas de atos e teses)
class TestCuradoria:
    def test_lista(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["cit"] = d["atos_citaveis"]
        est = {}
        for x in d["itens"]:
            est[(x["tipo"], x["estado"])] = est.get((x["tipo"], x["estado"]), 0) + 1
        print(len(d["itens"]), est, d["atos_citaveis"], d["teses_citaveis"])
        assert len(d["itens"]) == 54  # iter138: curadoria real aprovada
        assert est.get(("tese", "aprovada")) == 39 and est.get(("ato", "aprovada")) == 11 and est.get(("ato", "sem_rascunho")) == 4
        assert d["atos_citaveis"] == 12 and d["teses_citaveis"] == 39

    def test_nao_admin_403(self, cli):
        assert requests.get(f"{BASE}/admin/base-curada/propostas", headers=cli, timeout=30).status_code == 403
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": {}}, headers=cli, timeout=30)
        assert r.status_code == 403

    def test_aprovar_ato_data_invalida_cu02(self, adm):
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": {
            "numero": "8.213", "data": "24/07/1991", "vigencia_inicio": "1991-07-25", "fonte": "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"}, "autorizacao": {"curador": "TEST_curador", "parecer": "TEST_parecer de validacao"}}, headers=adm, timeout=30)  # iter182: CU-04 exige autorização
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-02", r.text

    def test_aprovar_ato_campo_faltando_cu01(self, adm):
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": {"numero": "8.213"}, "autorizacao": {"curador": "TEST_curador", "parecer": "TEST_parecer de validacao"}}, headers=adm, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-01", r.text

    @pytest.mark.skip(reason="iter138: curadoria agora é real; não gravar em db.base_aprovacoes (aprovar/recusar mudaria a base em produção)")
    def test_aprovar_ato(self, adm):
        lst = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        prop = next(x for x in lst["itens"] if x["tipo"] == "ato" and x["codigo"] == "AT-01")["proposta"]
        CRIADOS["decisoes"].append(("ato", "AT-01"))
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "aprovar", "campos": prop}, headers=adm, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        print("citaveis", EST["cit"], "->", d["atos_citaveis"])
        assert d["atos_citaveis"] == EST["cit"] + 1
        assert next(x for x in d["itens"] if x["codigo"] == "AT-01")["estado"] == "aprovada"

    def test_tese_ato_inexistente_cu03(self, adm):
        lst = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        t = next(x for x in lst["itens"] if x["tipo"] == "tese")  # iter138: todas aprovadas; CU-03 recusa antes de gravar
        r = requests.post(f"{BASE}/admin/base-curada/propostas/tese/{t['codigo']}", json={"acao": "aprovar", "campos": {**t["proposta"], "ato_fundamento": "AT-999"}, "autorizacao": {"curador": "TEST_curador", "parecer": "TEST_parecer de validacao"}}, headers=adm, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CU-03", r.text

    @pytest.mark.skip(reason="iter138: curadoria agora é real; não gravar em db.base_aprovacoes (aprovar/recusar mudaria a base em produção)")
    def test_recusar_tese(self, adm):
        lst = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        t = [x for x in lst["itens"] if x["tipo"] == "tese" and x["estado"] == "rascunho"][-1]
        CRIADOS["decisoes"].append(("tese", t["codigo"]))
        r = requests.post(f"{BASE}/admin/base-curada/propostas/tese/{t['codigo']}", json={"acao": "recusar", "campos": t["proposta"]}, headers=adm, timeout=60)
        assert r.status_code == 200, r.text
        assert next(x for x in r.json()["itens"] if x["codigo"] == t["codigo"])["estado"] == "recusada"

    @pytest.mark.skip(reason="iter138: curadoria agora é real; não gravar em db.base_aprovacoes (aprovar/recusar mudaria a base em produção)")
    def test_recusar_depois_de_aprovar_reverte(self, adm):
        """Ato aprovado e depois recusado deveria deixar de ser citável (sem reiniciar o backend)."""
        r = requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-01", json={"acao": "recusar", "campos": {}}, headers=adm, timeout=60)
        assert r.status_code == 200, r.text
        print("citaveis depois de recusar:", r.json()["atos_citaveis"], "(antes de aprovar:", EST["cit"], ")")
        assert r.json()["atos_citaveis"] == EST["cit"]

    def test_tipo_invalido_e_codigo_inexistente(self, adm):
        assert requests.post(f"{BASE}/admin/base-curada/propostas/xx/AT-01", json={"acao": "recusar"}, headers=adm, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/admin/base-curada/propostas/ato/AT-999", json={"acao": "recusar"}, headers=adm, timeout=30).status_code == 404


# --- White label (marca própria)
class TestMarca:
    def test_get_sem_marca(self, esc):
        r = requests.get(f"{BASE}/office/marca", headers=esc, timeout=30)
        assert r.status_code == 200, r.text
        print(r.json())
        assert r.json()["ativa"] is False

    def test_cor_invalida_422(self, esc):
        assert requests.post(f"{BASE}/office/marca", json={"cor": "azul"}, headers=esc, timeout=30).status_code == 422

    def test_set_cor_e_logo(self, esc):
        assert requests.post(f"{BASE}/office/marca", json={"cor": "#1A5FB4"}, headers=esc, timeout=30).status_code == 200
        from PIL import Image
        b = io.BytesIO()
        Image.new("RGB", (120, 60), (26, 95, 180)).save(b, "PNG")
        r = requests.post(f"{BASE}/office/marca/logo", files={"file": ("TEST_logo.png", b.getvalue(), "image/png")}, headers=esc, timeout=60)
        assert r.status_code == 200, r.text
        assert requests.post(f"{BASE}/office/marca/logo", files={"file": ("x.png", b"naoimagem", "image/png")}, headers=esc, timeout=30).status_code == 400
        g = requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()
        assert g["cor"] == "#1A5FB4" and g["tem_logo"] is True

    def _pdf(self, esc):
        if "vid" not in EST:
            vid = f"TEST_v_{uuid.uuid4().hex[:8]}"
            DB.artifact_versions.insert_one({"version_id": vid, "office_id": S["office_id"], "case_id": S["case_id"], "artifact_id": f"TEST_a_{vid}", "version": 1,
                                             "norm_version": "TEST", "hash": "0" * 64, "artifact_type": "relatorio", "author_id": S["o_uid"],
                                             "created_at": datetime.now(timezone.utc), "content": {"ferramenta": "leitura_cnis", "titulo": "TEST_ Leitura do CNIS", "resultado": {}}})
            CRIADOS["versions"].append(vid)
            EST["vid"] = vid
        r = requests.post(f"{BASE}/office/versions/{EST['vid']}/pdf-link", headers=esc, timeout=30)
        assert r.status_code == 200, r.text
        p = requests.get(BASE.rsplit("/api", 1)[0] + r.json()["url"], timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:200]
        return p.content

    def test_pdf_sem_marca(self, esc):
        pdf = self._pdf(esc)
        assert b"/Subtype /Image" not in pdf

    def test_pdf_com_marca(self, esc):
        sub = DB.subscriptions.find_one({"office_id": S["office_id"]}, {"_id": 0, "marca_propria": 1})
        CRIADOS["sub"] = "created" if sub is None else bool(sub.get("marca_propria"))
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"office_id": S["office_id"], "marca_propria": True}}, upsert=True)
        assert requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()["ativa"] is True
        pdf = self._pdf(esc)
        assert b"/Subtype /Image" in pdf
        open("/tmp/it136_marca.pdf", "wb").write(pdf)
