"""iter403 UI helper: gera boleto PNG (válido/inválido) + XML e cria/apaga fornecedor TEST com Pix. Uso: python ui_iter403_files.py setup|clean"""
import json, os, sys, requests
sys.argv_saved = list(sys.argv)
sys.path.insert(0, os.path.dirname(__file__))
from test_iter402_boleto_resumo_nfwa import linha_valida, boleto_png, API, OWN, CNPJ_A  # noqa

if sys.argv_saved[1] == "setup":
    open("/tmp/i403_ok.png", "wb").write(boleto_png(linha_valida()))
    open("/tmp/i403_bad.png", "wb").write(boleto_png(linha_valida(quebrar=True)))
    x = (f'<?xml version="1.0"?><nfeProc><NFe><infNFe><ide><nNF>000555</nNF><dhEmi>2026-12-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>{CNPJ_A}</CNPJ>'
         f'<xNome>TEST_Papelaria</xNome></emit><total><ICMSTot><vNF>99.90</vNF></ICMSTot></total><cobr><dup><dVenc>2026-12-30</dVenc></dup></cobr></infNFe></NFe></nfeProc>')
    open("/tmp/i403_nf.xml", "w").write(x)
    a = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": "TEST_FornBol UI403", "documento": "11.222.333/0001-81", "pix_tipo": "CNPJ", "pix_chave": CNPJ_A}, timeout=30)
    print(a.status_code, a.json().get("forn_id"))
    json.dump({"forn_id": a.json()["forn_id"], "linha_ok": linha_valida()}, open("/tmp/i403.json", "w"))
else:
    c = json.load(open("/tmp/i403.json"))
    d = requests.get(f"{API}/office/fornecedores", headers=OWN, timeout=30).json()
    print(json.dumps(d, ensure_ascii=False)[:1500])
    r = requests.delete(f"{API}/office/fornecedores/{c['forn_id']}", headers=OWN, timeout=30)
    print("del", r.status_code)
