# iter402: Pagar pela leitura (boleto da foto), Resumo semanal (PUT /office/resumo-semanal), Nota no WhatsApp (GET /nfse/doc/{token})
# Requer: python ui_setup_iter336_apoio.py setup && python ui_seed_iter399.py setup  (tokens em /tmp/iter336.json)
import io
import json
import os
import uuid
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
CFG = json.load(open('/tmp/iter336.json'))
OWN = {"Authorization": f"Bearer {CFG['owner']['token']}"}
APO = {"Authorization": f"Bearer {CFG['apoio']['token']}"}
TAG = uuid.uuid4().hex[:4]
CNPJ_A = "11222333000181"
VENC = date(2026, 12, 28)
VALOR = 345.67


def _mod10(s):
    soma, p = 0, 2
    for c in reversed(s):
        x = int(c) * p
        soma += x // 10 + x % 10
        p = 1 if p == 2 else 2
    return str((10 - soma % 10) % 10)


def linha_valida(venc=VENC, valor=VALOR, quebrar=False):
    fator = str((venc - date(2025, 2, 22)).days + 1000).zfill(4)
    vl = str(int(round(valor * 100))).zfill(10)
    banco, livre = "0019", "0000002345678901234567"[:25].ljust(25, "0")
    base = banco + fator + vl + livre  # 43 dígitos sem DV
    soma, p = 0, 2
    for c in reversed(base):
        soma += int(c) * p
        p = 2 if p == 9 else p + 1
    dv = 11 - soma % 11
    dv = 1 if dv in (0, 10, 11) else dv
    if quebrar:
        dv = (dv % 9) + 1 if dv != 9 else 2
    c1 = banco + livre[0:5]
    c2 = livre[5:15]
    c3 = livre[15:25]
    return c1 + _mod10(c1) + c2 + _mod10(c2) + c3 + _mod10(c3) + str(dv) + fator + vl


def fmt(l):
    return f"{l[0:5]}.{l[5:10]} {l[10:15]}.{l[15:21]} {l[21:26]}.{l[26:32]} {l[32]} {l[33:]}"


def boleto_png(linha):
    img = Image.new("RGB", (1400, 520), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except Exception:
        f = ImageFont.load_default()
    rows = ["Banco do Brasil  |  001-9", fmt(linha), "Beneficiário: TEST_Papelaria Ltda  CNPJ 11.222.333/0001-81",
            f"Vencimento: {VENC.strftime('%d/%m/%Y')}", "Valor do documento: R$ 345,67", "Nosso número: 23456789  Nº do documento: 7788"]
    for i, t in enumerate(rows):
        d.text((30, 30 + i * 75), t, fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def ler(data, name="boleto.png", ct="image/png", h=OWN):
    return requests.post(f"{API}/office/fornecedores/nota/ler", headers=h, files={"file": (name, data, ct)}, timeout=120)


@pytest.fixture(scope="module")
def forn():
    a = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": f"TEST_FornBol {TAG}", "documento": "11.222.333/0001-81", "pix_tipo": "CNPJ", "pix_chave": CNPJ_A}, timeout=30)
    assert a.status_code == 200, a.text
    yield a.json()
    requests.delete(f"{API}/office/fornecedores/{a.json()['forn_id']}", headers=OWN, timeout=30)


class TestBoletoFoto:
    def test_boleto_foto_linha_valida(self, forn):
        lv = linha_valida()
        r = ler(boleto_png(lv))
        assert r.status_code == 200, r.text
        j = r.json()
        print("AI valida:", j)
        assert j["fonte"] == "ia"
        assert j.get("linha") == lv, f"linha lida {j.get('linha')} != {lv}"
        assert not j.get("linha_invalida")
        assert j["valor"] == VALOR and j["vencimento"] == VENC.isoformat()
        assert j["fornecedor"] and j["fornecedor"]["forn_id"] == forn["forn_id"]

    def test_boleto_foto_linha_invalida(self, forn):
        r = ler(boleto_png(linha_valida(quebrar=True)))
        assert r.status_code == 200, r.text
        j = r.json()
        print("AI invalida:", j)
        assert j.get("linha") is None and j.get("linha_invalida") is True

    def test_xml_regressao(self, forn):
        x = (f'<?xml version="1.0"?><nfeProc><NFe><infNFe><ide><nNF>000555</nNF><dhEmi>2026-12-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>{CNPJ_A}</CNPJ>'
             f'<xNome>TEST_Papelaria</xNome></emit><total><ICMSTot><vNF>99.90</vNF></ICMSTot></total><cobr><dup><dVenc>2026-12-30</dVenc></dup></cobr></infNFe></NFe></nfeProc>').encode()
        r = ler(x, "n.xml", "text/xml")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["fonte"] == "xml" and j["numero"] == "555" and j["valor"] == 99.9 and j["vencimento"] == "2026-12-30" and j["linha"] is None
        assert j["fornecedor"]["forn_id"] == forn["forn_id"]

    def test_apoio_403(self):
        assert ler(b"<x/>", "n.xml", "text/xml", h=APO).status_code == 403


class TestNfDocPublico:
    @pytest.mark.parametrize("tok", ["abc", "x" * 19, "x" * 32, "TEST_00000000000000000000000000000000"])
    def test_token_invalido_404(self, tok):
        r = requests.get(f"{API}/nfse/doc/{tok}", timeout=30)
        assert r.status_code == 404, r.text
        assert r.json().get("detail") == "link_expirado"


class TestResumoSemanal:
    def test_default_true_e_toggle(self):
        g = requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30)
        assert g.status_code == 200, g.text
        assert g.json()["resumo_semanal"] is True
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"ativo": False}, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30).json()["resumo_semanal"] is False
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"ativo": True}, timeout=30)
        assert r.status_code == 200
        assert requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30).json()["resumo_semanal"] is True

    def test_apoio_403(self):
        assert requests.put(f"{API}/office/resumo-semanal", headers=APO, json={"ativo": False}, timeout=30).status_code == 403
        assert requests.get(f"{API}/office/conferencia-nf/envio", headers=APO, timeout=30).status_code == 403

    def test_sem_token_401(self):
        assert requests.put(f"{API}/office/resumo-semanal", json={"ativo": False}, timeout=30).status_code in (401, 403)

    def test_body_invalido_422(self):
        assert requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={}, timeout=30).status_code == 422
