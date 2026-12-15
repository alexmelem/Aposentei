"""Iter290: pedido de documentos ao cliente (link público), NF-e guiada (conferência, sem ACBr), autopreencher, Integra IC-09.
Requer: python ui_setup_iter286.py setup (escreve /tmp/ui286.json). NUNCA chama confirmar=true (ACBr/Serpro de produção)."""
import json
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CFG = json.load(open("/tmp/ui286.json"))
CID = f"TEST_cl_{uuid.uuid4().hex[:8]}"
CIDC = f"TEST_clc_{uuid.uuid4().hex[:8]}"
CNPJ = "11222333000181"
CNPJ_N = "11444777000161"
CNPJ_SEMEND = "45997418000153"
VINC = f"TEST_vinc_{uuid.uuid4().hex[:6]}"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 30


def H(k):
    return {"Authorization": f"Bearer {CFG[k]['tok']}"}


@pytest.fixture(scope="module", autouse=True)
def seed():
    for k in ("escritorio", "contabil"):
        db.office_clients.insert_one({"office_id": CFG[k]["oid"], "client_id": CID if k == "escritorio" else CIDC, "name": "TEST_ Joana Silva", "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc), "cpf": "52998224725", "email": "delivered@resend.dev",
                                      "whatsapp": "11988887777", "deleted_at": None, "endereco": {"logradouro": "Rua A", "numero": "10", "bairro": "Centro", "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"}})
    base = {"office_id": CFG["contabil"]["oid"], "nome": "TEST_ Emit", "uf": "SP", "codigo_municipio": "3550308", "removido_em": None}
    end = {"logradouro": "Rua B", "numero": "1", "bairro": "Centro", "cep": "01001000"}
    db.nfse_emitentes.insert_many([{**base, **end, "cnpj": CNPJ, "regime": "simples"}, {**base, **end, "cnpj": CNPJ_N, "regime": "normal"}, {**base, "cnpj": CNPJ_SEMEND, "regime": "simples"}])
    db.integra_vinculados.insert_one({"office_id": CFG["contabil"]["oid"], "vinc_id": VINC, "nome": "TEST_ V", "documento": CNPJ, "client_id": CIDC, "removido_em": None})
    yield
    oids = [CFG[k]["oid"] for k in ("escritorio", "contabil")]
    db.office_clients.delete_many({"client_id": {"$in": [CID, CIDC]}, "office_id": {"$in": oids}})
    db.doc_pedidos.delete_many({"client_id": {"$in": [CID, CIDC]}, "office_id": {"$in": oids}})
    db.office_client_docs.delete_many({"client_id": {"$in": [CID, CIDC]}, "office_id": {"$in": oids}})
    db.nfse_emitentes.delete_many({"office_id": CFG["contabil"]["oid"], "cnpj": {"$in": [CNPJ, CNPJ_N, CNPJ_SEMEND]}})
    db.integra_vinculados.delete_many({"vinc_id": VINC})


# ---- Pedido de documentos
class TestPedidoDocs:
    st = {}

    def test_criar(self):
        r = requests.post(f"{BASE}/office/clients/{CID}/pedido-docs", json={"kinds": ["cnis", "procuracao_ecac"], "email": True}, headers=H("escritorio"))
        assert r.status_code == 200, r.text
        d = r.json()
        assert "/api/pedido/" in d["url"] and d["url"].startswith("http"), d["url"]
        assert d["whatsapp"].startswith("https://wa.me/5511988887777?text="), d["whatsapp"]
        assert "CNIS" in d["mensagem"] and "e-CAC" in d["mensagem"] and "Olá, TEST_!" in d["mensagem"]
        assert isinstance(d["email_enviado"], bool)
        print("email_enviado:", d["email_enviado"])
        TestPedidoDocs.st["tok"] = d["url"].rsplit("/", 1)[1]

    def test_kinds_invalidos_422(self):
        r = requests.post(f"{BASE}/office/clients/{CID}/pedido-docs", json={"kinds": ["xyz"]}, headers=H("escritorio"))
        assert r.status_code == 422

    def test_lista_sem_token(self):
        r = requests.get(f"{BASE}/office/clients/{CID}/pedidos", headers=H("escritorio"))
        assert r.status_code == 200
        ps = r.json()["pedidos"]
        assert ps and all("token" not in p for p in ps)

    def test_outro_escritorio_404(self):
        for k in ("empresa",):
            assert requests.post(f"{BASE}/office/clients/{CID}/pedido-docs", json={"kinds": ["cnis"]}, headers=H(k)).status_code == 404
            assert requests.get(f"{BASE}/office/clients/{CID}/pedidos", headers=H(k)).status_code == 404

    def test_pagina_html(self):
        r = requests.get(f"{BASE}/pedido/{self.st['tok']}")
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        t = r.text
        assert "cav.receita.fazenda.gov.br" in t and "Já fiz" in t and "type='file'" in t and "Meu INSS" in t

    def test_token_invalido_404(self):
        assert requests.get(f"{BASE}/pedido/naoexiste123").status_code == 404
        assert requests.post(f"{BASE}/pedido/naoexiste123/feito", data={"kind": "procuracao_ecac"}).status_code == 404

    def test_enviar_tipo_invalido_415(self):
        r = requests.post(f"{BASE}/pedido/{self.st['tok']}/enviar", data={"kind": "cnis"}, files={"file": ("a.txt", b"hello world text", "text/plain")}, allow_redirects=False)
        assert r.status_code == 415

    def test_enviar_kind_errado_422(self):
        r = requests.post(f"{BASE}/pedido/{self.st['tok']}/enviar", data={"kind": "procuracao_ecac"}, files={"file": ("a.pdf", PDF, "application/pdf")}, allow_redirects=False)
        assert r.status_code == 422

    def test_enviar_pdf_303_e_pasta(self):
        r = requests.post(f"{BASE}/pedido/{self.st['tok']}/enviar", data={"kind": "cnis"}, files={"file": ("cnis.pdf", PDF, "application/pdf")}, allow_redirects=False)
        assert r.status_code == 303, r.text
        assert r.headers["location"].endswith(f"/api/pedido/{self.st['tok']}")
        d = db.office_client_docs.find_one({"office_id": CFG["escritorio"]["oid"], "client_id": CID, "origem": "cliente"})
        assert d and d["kind"] == "cnis" and d["content_type"] == "application/pdf"
        p = db.doc_pedidos.find_one({"token": self.st["tok"]})
        assert next(i for i in p["itens"] if i["kind"] == "cnis")["feito"] is True
        assert "Recebido" in requests.get(f"{BASE}/pedido/{self.st['tok']}").text

    def test_feito_ecac(self):
        r = requests.post(f"{BASE}/pedido/{self.st['tok']}/feito", data={"kind": "procuracao_ecac"}, allow_redirects=False)
        assert r.status_code == 303
        p = db.doc_pedidos.find_one({"token": self.st["tok"]})
        assert all(i["feito"] for i in p["itens"])

    def test_ficha_checklist_kinds(self):
        r = requests.get(f"{BASE}/office/clients/{CID}/ficha", headers=H("escritorio"))
        assert r.status_code == 200
        ck = r.json()["checklist"]
        kinds = json.dumps(ck)
        assert "procuracao_ecac" in kinds and "fiscal" in kinds
        print("checklist:", [(i["kind"], i["status"], len(i["arquivos"])) for i in ck["itens"] if i["kind"] in ("cnis", "procuracao_ecac", "fiscal")])


FORM_OK = {"natureza": "Venda", "destinatario": {"nome": "TEST_ Joana", "documento": "52998224725", "logradouro": "Rua A", "numero": "10", "bairro": "C", "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"},
           "itens": [{"descricao": "TEST_ Caneta", "ncm": "96081000", "cfop": "5102", "unidade": "UN", "quantidade": 2, "valor_unitario": 3.5}], "pagamento": {"forma": "17"}}


# ---- NF-e guiada (sem confirmar) e autopreencher
class TestNfeGuiada:
    def test_conferencia_ok(self):
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ, "client_id": CIDC, "form": FORM_OK}, headers=H("contabil"))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["conferencia"] is True and d["avisos"] == [] and d["total"] == 7.0 and d["itens"] == 1 and d["numero"] == 1

    def test_conferencia_avisos(self):
        f = {"itens": [{"descricao": "X", "ncm": "12", "cfop": "51", "quantidade": 0, "valor_unitario": 1}]}
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ, "form": f}, headers=H("contabil"))
        assert r.status_code == 200, r.text
        av = " ".join(r.json()["avisos"])
        assert "NCM" in av and "CFOP" in av and "quantidade" in av and "CPF ou CNPJ" in av

    def test_nfce_sem_destinatario_ok(self):
        f = {**FORM_OK, "destinatario": {}}
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 65, "cnpj": CNPJ, "form": f}, headers=H("contabil"))
        assert r.status_code == 200 and r.json()["avisos"] == []

    def test_erros_ng(self):
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ_SEMEND, "form": FORM_OK}, headers=H("contabil"))
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NG-03"
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ_N, "form": FORM_OK}, headers=H("contabil"))
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NG-02"
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": "99999999000199", "form": FORM_OK}, headers=H("contabil"))
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "NF-06"

    def test_campos_malformados_nao_500(self):
        f = {**FORM_OK, "itens": [{**FORM_OK["itens"][0], "quantidade": "abc"}]}
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ, "form": f}, headers=H("contabil"))
        assert r.status_code == 422, f"{r.status_code} {r.text[:200]}"

    def test_itens_string_nao_500(self):
        r = requests.post(f"{BASE}/office/acbr/nfe-guiada", json={"modelo": 55, "cnpj": CNPJ, "form": {"itens": "abc"}}, headers=H("contabil"))
        assert r.status_code == 422, f"{r.status_code} {r.text[:200]}"

    def test_auto_cliente(self):
        r = requests.get(f"{BASE}/office/acbr/autopreencher", params={"fonte": "cliente", "client_id": CIDC}, headers=H("contabil"))
        assert r.status_code == 200
        d = r.json()["destinatario"]
        assert d["nome"] == "TEST_ Joana Silva" and d["documento"] == "52998224725" and d["codigo_municipio"] == "3550308"

    def test_auto_estoque_ultima_invalida(self):
        r = requests.get(f"{BASE}/office/acbr/autopreencher", params={"fonte": "estoque"}, headers=H("contabil"))
        assert r.status_code == 200 and isinstance(r.json()["produtos"], list)
        r = requests.get(f"{BASE}/office/acbr/autopreencher", params={"fonte": "ultima", "client_id": CIDC}, headers=H("contabil"))
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "AP-02"
        r = requests.get(f"{BASE}/office/acbr/autopreencher", params={"fonte": "zzz"}, headers=H("contabil"))
        assert r.status_code == 422

    def test_auto_xml(self):
        xml = ("<nfeProc xmlns='http://www.portalfiscal.inf.br/nfe'><NFe><infNFe Id='NFe1'><ide><natOp>Venda de mercadoria</natOp></ide>"
               "<dest><CNPJ>11222333000181</CNPJ><xNome>TEST_ Loja</xNome><enderDest><xLgr>Rua X</xLgr><nro>5</nro><xBairro>B</xBairro><cMun>3550308</cMun><xMun>SP</xMun><UF>SP</UF><CEP>01001000</CEP></enderDest></dest>"
               "<det nItem='1'><prod><cProd>P1</cProd><xProd>TEST_ Lapis</xProd><NCM>96091000</NCM><CFOP>5102</CFOP><uCom>UN</uCom><qCom>3.0000</qCom><vUnCom>1.50</vUnCom></prod></det></infNFe></NFe></nfeProc>")
        r = requests.post(f"{BASE}/office/acbr/autopreencher/xml", json={"xml": xml}, headers=H("contabil"))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["destinatario"]["documento"] == "11222333000181" and d["itens"][0]["ncm"] == "96091000" and d["itens"][0]["quantidade"] == 3.0
        r = requests.post(f"{BASE}/office/acbr/autopreencher/xml", json={"xml": "isto nao e um xml valido <<<"}, headers=H("contabil"))
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "AP-04"


# ---- Integra: Emitir/Declarar exigem conferência
class TestIntegra:
    def test_emitir_sem_confirmar_409(self):
        r = requests.post(f"{BASE}/office/integra-contador/vinculados/{VINC}/chamar", json={"servico": "pgdasd_das", "dados": {}}, headers=H("contabil"))
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "IC-09", r.text
