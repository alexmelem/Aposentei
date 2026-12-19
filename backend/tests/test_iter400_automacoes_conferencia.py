"""iter400: envio da conferência ao contador (e-mail + link público do PDF), leitura da nota do fornecedor (XML/IA) e nota automática (config).
Requer: python tests/ui_setup_iter336_apoio.py setup && python tests/ui_seed_iter399.py setup (pagamento pago TEST_pgui1, valor 150)."""
import io
import json
import os
import time

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CFG = json.load(open('/tmp/iter336.json'))
OID = CFG['owner']['office_id']
OWNER = {"Authorization": f"Bearer {CFG['owner']['token']}"}
APOIO = {"Authorization": f"Bearer {CFG['apoio']['token']}"}
OUTRO = {"Authorization": f"Bearer {CFG['outro']['token']}"}
PID = "TEST_pgui1"
CNPJ = "11222333000181"
MES = time.strftime("%Y-%m")

XML = ("<nfeProc><NFe><infNFe><ide><nNF>000123</nNF><dhEmi>2026-11-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>11222333000181</CNPJ>"
       "<xNome>TEST_Papelaria Ltda</xNome></emit><dest><CNPJ>99888777000100</CNPJ><xNome>Outro</xNome></dest><total><ICMSTot><vNF>150.00</vNF></ICMSTot></total></infNFe></NFe></nfeProc>")


def _det(r):
    try:
        d = r.json().get("detail")
        return d.get("codigo") if isinstance(d, dict) else d
    except Exception:
        return None


# ---- Envio ao contador (config)
class TestEnvioConfig:
    def test_get_owner(self):
        r = requests.get(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER)
        assert r.status_code == 200 and set(r.json()) >= {"email", "ativo", "ultimo"}

    def test_get_apoio_403(self):
        assert requests.get(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=APOIO).status_code == 403

    def test_put_apoio_403(self):
        assert requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=APOIO, json={"email": "delivered@resend.dev", "ativo": True}).status_code == 403

    def test_put_unauth_401(self):
        assert requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", json={"email": "delivered@resend.dev", "ativo": True}).status_code in (401, 403)

    def test_put_ativo_invalid_422(self):
        r = requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER, json={"email": "nao-email", "ativo": True})
        assert r.status_code == 422 and _det(r) == "CF-04"

    def test_put_valid_and_persist(self):
        r = requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER, json={"email": " Delivered@Resend.dev ", "ativo": True, "to": "x@evil.com", "html": "<b>x</b>"})
        assert r.status_code == 200 and r.json()["ok"] is True
        g = requests.get(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER).json()
        assert g["email"] == "delivered@resend.dev" and g["ativo"] is True
        assert "evil" not in json.dumps(DB.offices.find_one({"office_id": OID}, {"_id": 0, "conf_contador": 1}))


# ---- Envio agora (e-mail real para delivered@resend.dev) + link público
class TestEnviarAgora:
    def test_enviar_fluxo(self):
        url = f"{BASE_URL}/api/office/conferencia-nf/enviar"
        # mes inválido
        assert requests.post(url, headers=OWNER, params={"mes": "2026-1"}).status_code == 422
        assert requests.post(url, headers=OWNER).status_code == 422
        # apoio
        assert requests.post(url, headers=APOIO, params={"mes": MES}).status_code == 403
        # e-mail inválido salvo (ativo False permite) -> CF-04
        requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER, json={"email": "nada", "ativo": False})
        r = requests.post(url, headers=OWNER, params={"mes": MES})
        assert r.status_code == 422 and _det(r) == "CF-04", r.text
        # falha do provedor: destinatário conta demo -> send_email devolve None -> 503 CF-06 (nada é enviado)
        requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER, json={"email": "revisao@aposentei.com", "ativo": False})
        r = requests.post(url, headers=OWNER, params={"mes": MES})
        assert r.status_code == 503 and _det(r) == "CF-06", r.text
        # sucesso
        requests.put(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER, json={"email": "delivered@resend.dev", "ativo": True})
        antes = DB.conf_links.count_documents({"office_id": OID})
        r = requests.post(url, headers=OWNER, params={"mes": MES}, json={"to": "x@evil.com", "subject": "hack", "html": "<form>"})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True and isinstance(j["email_id"], str) and j["email_id"]
        g = requests.get(f"{BASE_URL}/api/office/conferencia-nf/envio", headers=OWNER).json()
        assert g["ultimo"]["mes"] == MES and g["ultimo"]["para"] == "delivered@resend.dev"
        # 429 na sequência
        r2 = requests.post(url, headers=OWNER, params={"mes": MES})
        assert r2.status_code == 429 and _det(r2) == "CF-05"
        # link público
        lk = DB.conf_links.find({"office_id": OID, "mes": MES}).sort("em", -1).limit(1)[0]
        assert DB.conf_links.count_documents({"office_id": OID}) > antes
        d = requests.get(f"{BASE_URL}/api/conferencia/doc/{lk['token']}")
        assert d.status_code == 200 and d.content[:4] == b"%PDF" and "pdf" in d.headers.get("content-type", "")

    def test_doc_invalid_404(self):
        assert requests.get(f"{BASE_URL}/api/conferencia/doc/tokeninvalidoTEST_abcdefghijk").status_code == 404
        assert requests.get(f"{BASE_URL}/api/conferencia/doc/curto").status_code == 404


# ---- Leitura da nota do fornecedor
class TestNotaLer:
    url = f"{BASE_URL}/api/office/fornecedores/pagamentos/{PID}/nota/ler"

    def test_xml(self):
        r = requests.post(self.url, headers=OWNER, files={"file": ("nota.xml", XML.encode(), "text/xml")})
        assert r.status_code == 200, r.text
        j = r.json()
        assert (j["numero"], j["valor"], j["emitente"], j["cnpj"], j["data"], j["fonte"], j["valor_confere"]) == ("123", 150.0, "TEST_Papelaria Ltda", CNPJ, "2026-11-10", "xml", True)

    def test_xml_bom_and_diff(self):
        x = XML.replace("150.00", "80.00")
        r = requests.post(self.url, headers=OWNER, files={"file": ("nota.xml", b"\xef\xbb\xbf" + ('<?xml version="1.0" encoding="UTF-8"?>\n' + x).encode(), "application/xml")})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["fonte"] == "xml" and j["valor"] == 80.0 and j["numero"] == "123" and j["valor_confere"] is False

    def test_save_bom_xml(self):
        """O XML com BOM que a leitura aceita também precisa ser aceito ao salvar a nota."""
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{PID}/nota", headers=OWNER, data={"numero": "123"},
                          files={"file": ("nota.xml", b"\xef\xbb\xbf" + XML.encode(), "text/xml")})
        assert r.status_code == 200, r.text
        assert r.json()["arquivo"] is True
        n = DB.forn_pagamentos.find_one({"office_id": OID, "pag_id": PID}, {"_id": 0, "nota": 1})["nota"]
        assert n["numero"] == "123" and n["content_type"] == "application/xml"

    def test_pdf_ai(self):
        from reportlab.pdfgen import canvas
        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        for i, t in enumerate(["NOTA FISCAL DE SERVICO ELETRONICA - NFS-e", "Numero da nota: 4567", "Data de emissao: 2026-11-20",
                               "Emitente: TEST Papelaria Central Ltda  CNPJ 11.222.333/0001-81", "VALOR TOTAL DA NOTA: R$ 150,00"]):
            c.drawString(60, 780 - i * 24, t)
        c.save()
        r = requests.post(self.url, headers=OWNER, files={"file": ("nota.pdf", buf.getvalue(), "application/pdf")}, timeout=120)
        assert r.status_code in (200, 502), r.text
        if r.status_code == 502:
            assert _det(r) == "FN-08"
            pytest.skip("IA indisponível (FN-08)")
        j = r.json()
        print("IA:", j)
        assert j["fonte"] == "ia" and j["numero"] == "4567" and j["valor"] == 150.0 and j["valor_confere"] is True

    def test_txt_415(self):
        r = requests.post(self.url, headers=OWNER, files={"file": ("a.txt", b"numero 1 valor 2", "text/plain")})
        assert r.status_code == 415 and _det(r) == "FN-07"

    def test_unknown_pid_404(self):
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/TEST_naoexiste/nota/ler", headers=OWNER, files={"file": ("n.xml", XML.encode(), "text/xml")})
        assert r.status_code == 404

    def test_other_office_404(self):
        r = requests.post(self.url, headers=OUTRO, files={"file": ("n.xml", XML.encode(), "text/xml")})
        assert r.status_code in (403, 404)

    def test_apoio_403(self):
        assert requests.post(self.url, headers=APOIO, files={"file": ("n.xml", XML.encode(), "text/xml")}).status_code == 403


# ---- Nota automática (só configuração; nenhuma nota real é emitida)
class TestNfAuto:
    url = f"{BASE_URL}/api/office/nf-automatica"

    @pytest.fixture(autouse=True, scope="class")
    def _cleanup(self):
        yield
        DB.nfse_emitentes.delete_many({"office_id": OID, "cnpj": CNPJ, "razao": "TEST_Emitente iter400"})
        DB.offices.update_one({"office_id": OID}, {"$set": {"nf_auto.ativo": False}})

    def test_flow(self):
        assert requests.get(self.url, headers=APOIO).status_code == 403
        assert requests.put(self.url, headers=APOIO, json={"ativo": False}).status_code == 403
        g = requests.get(self.url, headers=OWNER)
        assert g.status_code == 200 and isinstance(g.json()["emitentes"], list)
        body = {"ativo": True, "cnpj": "11.222.333/0001-81", "codigo_servico": "010101", "aliquota": 2}
        r = requests.put(self.url, headers=OWNER, json=body)
        assert r.status_code == 422 and _det(r) == "NA-01"
        DB.nfse_emitentes.insert_one({"office_id": OID, "cnpj": CNPJ, "razao": "TEST_Emitente iter400", "certificado_ok": False, "removido_em": None})
        r = requests.put(self.url, headers=OWNER, json=body)
        assert r.status_code == 422 and _det(r) == "NA-02"
        DB.nfse_emitentes.update_one({"office_id": OID, "cnpj": CNPJ, "razao": "TEST_Emitente iter400"}, {"$set": {"certificado_ok": True}})
        r = requests.put(self.url, headers=OWNER, json={**body, "codigo_servico": "12a"})
        assert r.status_code == 422 and _det(r) == "NA-03"
        r = requests.put(self.url, headers=OWNER, json={**body, "aliquota": 9})
        assert r.status_code == 422
        r = requests.put(self.url, headers=OWNER, json=body)
        assert r.status_code == 200
        g = requests.get(self.url, headers=OWNER).json()
        assert g["ativo"] is True and g["cnpj"] == CNPJ and g["codigo_servico"] == "010101" and g["aliquota"] == 2
        assert any(e["cnpj"] == CNPJ and e["certificado_ok"] for e in g["emitentes"])
        assert requests.put(self.url, headers=OWNER, json={"ativo": False, "cnpj": CNPJ}).status_code == 200
        assert requests.get(self.url, headers=OWNER).json()["ativo"] is False
