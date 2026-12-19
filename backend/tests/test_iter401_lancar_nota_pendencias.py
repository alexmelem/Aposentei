# iter401: Lançar pela nota (POST /office/fornecedores/nota/ler) + Pendências no Início (GET /office/conferencia-nf/resumo)
# Requer: python ui_setup_iter336_apoio.py setup && python ui_seed_iter399.py setup  (tokens em /tmp/iter336.json)
import io
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
CFG = json.load(open('/tmp/iter336.json'))
OWN = {"Authorization": f"Bearer {CFG['owner']['token']}"}
APO = {"Authorization": f"Bearer {CFG['apoio']['token']}"}
OUT = {"Authorization": f"Bearer {CFG['outro']['token']}"}
TAG = uuid.uuid4().hex[:4]
CNPJ_A = "11222333000181"   # fornecedor cadastrado no escritório do dono
CNPJ_X = "45997418000153"   # só existe no "outro" escritório
CNPJ_N = "60701190000104"   # ninguém tem


def nfe_xml(cnpj, numero="000123", valor="1234.50", venc="2026-12-20", bom=False, nome="TEST_Papelaria Ltda"):
    x = (f'<?xml version="1.0" encoding="UTF-8"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe><ide><nNF>{numero}</nNF>'
         f'<dhEmi>2026-12-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>{cnpj}</CNPJ><xNome>{nome}</xNome></emit><total><ICMSTot><vNF>{valor}</vNF></ICMSTot></total>'
         f'<cobr><dup><nDup>001</nDup><dVenc>{venc}</dVenc><vDup>{valor}</vDup></dup></cobr></infNFe></NFe></nfeProc>')
    b = x.encode()
    return (b"\xef\xbb\xbf" + b) if bom else b


def ler(data, h=OWN, name="nota.xml", ct="text/xml"):
    return requests.post(f"{API}/office/fornecedores/nota/ler", headers=h, files={"file": (name, data, ct)}, timeout=90)


@pytest.fixture(scope="module")
def fornecedores():
    a = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": f"TEST_FornA {TAG}", "documento": "11.222.333/0001-81", "pix_tipo": "CNPJ", "pix_chave": CNPJ_A}, timeout=30)
    assert a.status_code == 200, a.text
    x = requests.post(f"{API}/office/fornecedores", headers=OUT, json={"nome": f"TEST_FornX {TAG}", "documento": CNPJ_X}, timeout=30)
    assert x.status_code == 200, x.text
    # removido (soft-delete) não deve casar
    r = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": f"TEST_FornRem {TAG}", "documento": CNPJ_N}, timeout=30).json()
    requests.delete(f"{API}/office/fornecedores/{r['forn_id']}", headers=OWN, timeout=30)
    yield {"a": a.json(), "x": x.json(), "rem": r}
    requests.delete(f"{API}/office/fornecedores/{a.json()['forn_id']}", headers=OWN, timeout=30)
    requests.delete(f"{API}/office/fornecedores/{x.json()['forn_id']}", headers=OUT, timeout=30)


class TestLancarPelaNota:
    def test_xml_fornecedor_conhecido(self, fornecedores):
        r = ler(nfe_xml(CNPJ_A))
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["numero"] == "123" and j["valor"] == 1234.5 and j["emitente"] == "TEST_Papelaria Ltda"
        assert j["cnpj"] == CNPJ_A and j["data"] == "2026-12-10" and j["vencimento"] == "2026-12-20"
        assert j["linha"] is None and j["fonte"] == "xml"
        assert j["fornecedor"] == {"forn_id": fornecedores["a"]["forn_id"], "nome": fornecedores["a"]["nome"], "tem_pix": True}

    def test_xml_com_bom(self, fornecedores):
        j = ler(nfe_xml(CNPJ_A, bom=True)).json()
        assert j["fonte"] == "xml" and j["numero"] == "123" and j["fornecedor"]["forn_id"] == fornecedores["a"]["forn_id"]

    def test_xml_cnpj_desconhecido_e_removido(self, fornecedores):
        j = ler(nfe_xml(CNPJ_N)).json()
        assert j["cnpj"] == CNPJ_N and j["fornecedor"] is None

    def test_outro_escritorio_nunca_casa(self, fornecedores):
        assert ler(nfe_xml(CNPJ_X)).json()["fornecedor"] is None
        jx = ler(nfe_xml(CNPJ_A), h=OUT).json()
        assert jx["fornecedor"] is None
        assert ler(nfe_xml(CNPJ_X), h=OUT).json()["fornecedor"]["forn_id"] == fornecedores["x"]["forn_id"]

    def test_xml_sem_dvenc(self, fornecedores):
        x = nfe_xml(CNPJ_A).replace(b"<cobr><dup><nDup>001</nDup><dVenc>2026-12-20</dVenc><vDup>1234.50</vDup></dup></cobr>", b"")
        j = ler(x).json()
        assert j["vencimento"] is None and j["valor"] == 1234.5

    def test_xml_cnpj_formatado_vira_digitos(self, fornecedores):
        # NFS-e (ABRASF) com CNPJ formatado: deveria voltar só dígitos e achar o fornecedor
        x = (f'<CompNfse><Nfse><InfNfse><Numero>0045</Numero><DataEmissao>2026-12-05T09:00:00</DataEmissao><ValoresNfse><ValorLiquidoNfse>80.00</ValorLiquidoNfse></ValoresNfse>'
             f'<PrestadorServico><IdentificacaoPrestador><CpfCnpj><Cnpj>11.222.333/0001-81</Cnpj></CpfCnpj></IdentificacaoPrestador><RazaoSocial>TEST_Servicos SA</RazaoSocial></PrestadorServico>'
             f'</InfNfse></Nfse></CompNfse>').encode()
        j = ler(x).json()
        assert j["numero"] == "45" and j["valor"] == 80.0
        assert j["cnpj"] == CNPJ_A, f"cnpj não normalizado no XML: {j['cnpj']}"
        assert j["fornecedor"] is not None

    def test_txt_415(self):
        r = ler(b"isto nao e uma nota", name="a.txt", ct="text/plain")
        assert r.status_code == 415 and r.json()["detail"]["codigo"] == "FN-07"

    def test_apoio_403(self):
        assert ler(nfe_xml(CNPJ_A), h=APO).status_code == 403

    def test_sem_token_401(self):
        assert ler(nfe_xml(CNPJ_A), h={}).status_code in (401, 403)

    def test_png_via_ia(self, fornecedores):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (900, 400), "white")
        d = ImageDraw.Draw(im)
        for i, t in enumerate(["NOTA FISCAL DE SERVICO No 000456", "Emitente: TEST_Papelaria Ltda", "CNPJ 11.222.333/0001-81", "Emissao 10/12/2026  Vencimento 20/12/2026", "VALOR TOTAL R$ 80,00"]):
            d.text((20, 20 + i * 60), t, fill="black")
        buf = io.BytesIO(); im.save(buf, "PNG")
        r = ler(buf.getvalue(), name="nota.png", ct="image/png")
        assert r.status_code in (200, 502), r.text
        if r.status_code == 502:
            assert r.json()["detail"]["codigo"] == "FN-08"
        else:
            j = r.json(); print("IA:", j)
            assert j["fonte"] == "ia" and "fornecedor" in j


class TestRegressaoNotaPagamento:
    def test_nota_ler_pagamento(self):
        j = requests.post(f"{API}/office/fornecedores/pagamentos/TEST_pgui1/nota/ler", headers=OWN, files={"file": ("n.xml", nfe_xml(CNPJ_A, valor="150.00"), "text/xml")}, timeout=30).json()
        assert j["valor_confere"] is True and j["valor_pago"] == 150.0 and j["numero"] == "123"
        j2 = requests.post(f"{API}/office/fornecedores/pagamentos/TEST_pgui1/nota/ler", headers=OWN, files={"file": ("n.xml", nfe_xml(CNPJ_A, valor="999.00"), "text/xml")}, timeout=30).json()
        assert j2["valor_confere"] is False
        assert requests.post(f"{API}/office/fornecedores/pagamentos/naoexiste/nota/ler", headers=OWN, files={"file": ("n.xml", nfe_xml(CNPJ_A), "text/xml")}, timeout=30).status_code == 404

    def test_lancar_pagamento_e_guardar_nota(self, fornecedores):
        fid = fornecedores["a"]["forn_id"]
        p = requests.post(f"{API}/office/fornecedores/{fid}/pagamentos", headers=OWN, json={"descricao": "NF 123 · TEST_Papelaria Ltda", "valor": 1234.5, "vencimento": "2026-12-20", "forma": "PIX"}, timeout=30)
        assert p.status_code == 200, p.text
        pid = p.json()["pag_id"]
        n = requests.post(f"{API}/office/fornecedores/pagamentos/{pid}/nota", headers=OWN, data={"numero": "123"}, files={"file": ("n.xml", nfe_xml(CNPJ_A), "text/xml")}, timeout=30)
        assert n.status_code == 200 and n.json()["arquivo"] is True
        lst = requests.get(f"{API}/office/fornecedores", headers=OWN, timeout=30).json()
        pend = next(x for x in lst["pagamentos"] if x["pag_id"] == pid)
        assert pend["nota"]["numero"] == "123" and pend["valor"] == 1234.5 and pend["vencimento"] == "2026-12-20"


class TestResumoConferencia:
    def test_resumo_dono(self):
        r = requests.get(f"{API}/office/conferencia-nf/resumo", headers=OWN, timeout=60)
        assert r.status_code == 200, r.text
        ms = r.json()["meses"]
        hoje = datetime.now(timezone(timedelta(hours=-3))).date()
        assert [m["mes"] for m in ms] == [(hoje.replace(day=1) - timedelta(days=1)).strftime("%Y-%m"), hoje.strftime("%Y-%m")]
        for m in ms:
            assert all(isinstance(m[k], int) for k in ("pendencias", "sem_nota", "nota_sem_entrada", "fornecedor_sem_nota"))
            assert m["pendencias"] == m["sem_nota"] + m["nota_sem_entrada"] + m["fornecedor_sem_nota"]
        cur = ms[1]
        full = requests.get(f"{API}/office/conferencia-nf", headers=OWN, params={"mes": cur["mes"]}, timeout=60).json()
        assert cur["pendencias"] == full["pendencias"]
        assert cur["fornecedor_sem_nota"] >= 1  # TEST_pgui1 pago sem nota (seed)
        print("resumo:", ms)

    def test_resumo_apoio_403(self):
        assert requests.get(f"{API}/office/conferencia-nf/resumo", headers=APO, timeout=30).status_code == 403
