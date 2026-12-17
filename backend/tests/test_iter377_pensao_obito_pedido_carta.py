# Iter377: pensão por morte — ler certidão de óbito (IA), passo a passo do pedido no Meu INSS, carta ao dependente (e-mail / WhatsApp)
import io
import os

import pytest
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def certidao_png() -> bytes:
    img = Image.new("RGB", (1400, 1100), "white")
    dr = ImageDraw.Draw(img)
    try:
        f, fb = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT, 44)
    except OSError:
        f = fb = ImageFont.load_default()
    dr.text((380, 40), "CERTIDÃO DE ÓBITO", fill="black", font=fb)
    linhas = ["REPÚBLICA FEDERATIVA DO BRASIL - REGISTRO CIVIL DAS PESSOAS NATURAIS",
              "Nome do falecido: JOÃO TESTE DA SILVA", "CPF: 529.982.247-25", "Sexo: Masculino",
              "Data de nascimento: 20/03/1965", "Estado civil: Casado", "Profissão: pedreiro",
              "Data do óbito: 10/05/2024", "Local do óbito: Hospital Municipal, São Paulo - SP",
              "Causa da morte: infarto agudo do miocárdio",
              "Observações: deixou cônjuge MARIA TESTE DA SILVA e os filhos",
              "ANA TESTE DA SILVA (10 anos) e PEDRO TESTE DA SILVA (5 anos).",
              "Declarante: Maria Teste da Silva", "São Paulo, 12/05/2024. Oficial do Registro Civil."]
    for i, t in enumerate(linhas):
        dr.text((60, 140 + i * 62), t, fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login falhou")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i377 Pensao"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i377 Pensao"}, timeout=30).json()["case_id"]
    cid2 = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i377 SemPensao"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "", "sexo": "", "deficiencia_alvo": "",
                 "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2023-12-31", "empresa": "TEST Alfa", "tipo": "comum"}]})
    itens = [{"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": 3000, "empresa": "TEST Alfa"} for a in range(2015, 2024) for m in range(1, 13)]
    requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": itens})
    rp = requests.put(f"{API}/casos/{cid}/periodos/pensao", headers=H, timeout=30, json={"ativo": True, "obito": "", "nome": "", "dependentes": []})
    c = {"H": H, "caso": cid, "caso2": cid2, "cli": cli, "pen_put": rp.status_code}
    yield c
    for k in ("caso", "caso2"):
        db.casos_periodos.delete_many({"caso_id": c[k]})
        db.casos_salarios.delete_many({"caso_id": c[k]})
        db.office_cases.delete_one({"case_id": c[k]})
    for d in c.get("docs", []):
        db.office_client_docs.delete_one({"doc_id": d})
    db.office_clients.delete_one({"client_id": cli})


def per(c):
    return requests.get(f"{API}/casos/{c['caso']}/periodos", headers=c["H"], timeout=30).json()


class TestObito:
    def test_setup_ok(self, ctx):
        assert ctx["pen_put"] == 200

    def test_ler_unknown_doc_404(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/obito/doc_nao_existe/ler", headers=ctx["H"], timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PO-01", r.text

    def test_upload_and_list(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], timeout=60,
                          files={"file": ("TEST_certidao_obito.png", certidao_png(), "image/png")}, data={"kind": "certidao_obito"})
        assert r.status_code == 200, r.text
        assert r.json()["kind"] == "certidao_obito"
        ctx["doc"] = r.json()["doc_id"]
        ctx.setdefault("docs", []).append(ctx["doc"])
        lst = requests.get(f"{API}/casos/{ctx['caso']}/pensao/obito", headers=ctx["H"], timeout=30).json()["arquivos"]
        a = next(x for x in lst if x["doc_id"] == ctx["doc"])
        assert a["lido"] is False and a["resumo"] == ""

    def test_ler_fills_fields(self, ctx):
        n0 = db.motor_leituras.count_documents({"office_id": {"$exists": True}})
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/obito/{ctx['doc']}/ler", headers=ctx["H"], timeout=180)
        assert r.status_code == 200, r.text
        ctx["n_leit"] = db.motor_leituras.count_documents({"office_id": {"$exists": True}})
        assert ctx["n_leit"] == n0 + 1
        j = r.json()
        print("RESUMO:", j["resumo"])
        pn = j["periodos"]["pensao"]
        assert pn["ativo"] is True and pn["obito"] == "2024-05-10", pn
        assert "JOÃO" in pn["nome"].upper() or "JOAO" in pn["nome"].upper()
        nomes = [(d["nome"].upper(), d["parentesco"]) for d in pn["dependentes"]]
        print("DEPS:", nomes)
        assert any("MARIA" in n and p == "conjuge" for n, p in nomes)
        assert sum(1 for n, p in nomes if p == "filho") == 2
        assert j["periodos"].get("nascimento") == "1965-03-20" and j["periodos"].get("sexo") == "M", (j["periodos"].get("nascimento"), j["periodos"].get("sexo"))

    def test_reler_no_charge_no_overwrite_dedupe(self, ctx):
        p = per(ctx)["pensao"]
        p["nome"] = "TEST Nome Manual"
        assert requests.put(f"{API}/casos/{ctx['caso']}/periodos/pensao", headers=ctx["H"], json=p, timeout=30).status_code == 200
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/obito/{ctx['doc']}/ler", headers=ctx["H"], timeout=60)
        assert r.status_code == 200, r.text
        assert db.motor_leituras.count_documents({"office_id": {"$exists": True}}) == ctx["n_leit"]  # cached, AI/credit not used again
        pn = r.json()["periodos"]["pensao"]
        assert pn["nome"] == "TEST Nome Manual" and len(pn["dependentes"]) == 3
        assert "nada mudou" in r.json()["resumo"]
        lst = requests.get(f"{API}/casos/{ctx['caso']}/pensao/obito", headers=ctx["H"], timeout=30).json()["arquivos"]
        assert next(x for x in lst if x["doc_id"] == ctx["doc"])["lido"] is True

    def test_ler_blank_image_po02(self, ctx):
        b = io.BytesIO()
        Image.new("RGB", (600, 400), "white").save(b, "PNG")
        r = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], timeout=60,
                          files={"file": ("TEST_branco.png", b.getvalue(), "image/png")}, data={"kind": "certidao_obito"})
        d = r.json()["doc_id"]
        ctx["docs"].append(d)
        r2 = requests.post(f"{API}/casos/{ctx['caso']}/pensao/obito/{d}/ler", headers=ctx["H"], timeout=180)
        assert r2.status_code == 422 and r2.json()["detail"]["codigo"] == "PO-02", r2.text


class TestPedido:
    def test_pedido(self, ctx):
        r = requests.get(f"{API}/casos/{ctx['caso']}/pensao/pedido", headers=ctx["H"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ativo"] is True and len(j["passos"]) == 6
        assert "08/08/2024" in j["prazo"] and "06/11/2024" in j["prazo"], j["prazo"]
        assert len(j["grupos"]) == 4 and j["grupos"][0]["titulo"].startswith("Instituidor")
        it0 = {i["id"]: i["ok"] for i in j["grupos"][0]["itens"]}
        assert it0 == {"certidao_obito": True, "inst_doc": False, "inst_cnis": False}
        conj = next(g for g in j["grupos"] if "Cônjuge" in g["titulo"])
        assert [i["id"] for i in conj["itens"]] == ["dep_doc", "residencia", "casamento", "uniao"]
        assert j["faltam"] == sum(1 for g in j["grupos"] for i in g["itens"] if not i["ok"])

    def test_pedido_kind_upload_marks_ok(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], timeout=60,
                          files={"file": ("TEST_uniao.png", certidao_png(), "image/png")}, data={"kind": "uniao_estavel"})
        assert r.status_code == 200, r.text
        ctx["docs"].append(r.json()["doc_id"])
        j = requests.get(f"{API}/casos/{ctx['caso']}/pensao/pedido", headers=ctx["H"], timeout=30).json()
        conj = next(g for g in j["grupos"] if "Cônjuge" in g["titulo"])
        assert next(i for i in conj["itens"] if i["id"] == "uniao")["ok"] is True

    def test_pedido_aviso_sem_direito(self, ctx):
        p = per(ctx)["pensao"]
        p["dependentes"] = p["dependentes"] + [{"nome": "TEST Filho Adulto", "parentesco": "filho", "nascimento": "1990-01-01", "uniao_anos": 0}]
        assert requests.put(f"{API}/casos/{ctx['caso']}/periodos/pensao", headers=ctx["H"], json=p, timeout=30).status_code == 200
        j = requests.get(f"{API}/casos/{ctx['caso']}/pensao/pedido", headers=ctx["H"], timeout=30).json()
        g = next(g for g in j["grupos"] if "TEST Filho Adulto" in g["titulo"])
        assert g.get("aviso"), g


class TestCarta:
    def test_unauth(self, ctx):
        assert requests.post(f"{API}/casos/{ctx['caso']}/pensao/enviar", json={"email": "delivered@resend.dev"}, timeout=30).status_code == 401

    def test_pm02_inactive(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso2']}/pensao/enviar", headers=ctx["H"], json={"email": "delivered@resend.dev"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PM-02", r.text

    def test_pe01_no_email(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/enviar", headers=ctx["H"], json={}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PE-01", r.text

    def test_send_and_429(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/enviar", headers=ctx["H"], timeout=60,
                          json={"email": "delivered@resend.dev", "subject": "HACK", "html": "<b>x</b>", "to": "evil@example.com"})
        assert r.status_code == 200, r.text
        print("ENVIAR:", r.json())
        assert r.json()["enviado_para"] == "delivered@resend.dev"
        doc = db.casos_periodos.find_one({"caso_id": ctx["caso"]}, {"_id": 0, "pensao_enviada_para": 1})
        assert doc["pensao_enviada_para"] == "delivered@resend.dev"
        r2 = requests.post(f"{API}/casos/{ctx['caso']}/pensao/enviar", headers=ctx["H"], json={"email": "delivered@resend.dev"}, timeout=30)
        assert r2.status_code == 429 and r2.json()["detail"]["codigo"] == "PE-02", r2.text

    def test_whatsapp(self, ctx):
        db.office_clients.update_one({"client_id": ctx["cli"]}, {"$set": {"contact": "(11) 98765-4321"}})
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/whatsapp", headers=ctx["H"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["fone"] == "5511987654321", j
        link = j["texto"].split("vale 30 dias): ")[1].strip()
        assert link.startswith("https://") and "/api/pensao/pdf/" in link and "localhost" not in link, link
        pdf = requests.get(link, timeout=60)
        assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf")
        ctx["link"] = link
        print("WA TEXTO:", j["texto"][:400])

    def test_whatsapp_pm02(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso2']}/pensao/whatsapp", headers=ctx["H"], timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PM-02", r.text
