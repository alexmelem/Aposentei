"""iter404 UI helper: gera PNG de conta de luz (linha 48 válida/ inválida) e cria/apaga fornecedor TEST com o CNPJ da conta. Uso: python ui_iter404_files.py setup|clean"""
import json, os, sys, requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter404_consumo_resumo_wa import conta_consumo, quebrar, png, API, OWN  # noqa

if sys.argv[1] == "setup":
    l = conta_consumo(15780)
    open("/tmp/i404_ok.png", "wb").write(png(l))
    open("/tmp/i404_bad.png", "wb").write(png(quebrar(l)))
    a = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": "TEST_Equatorial UI404", "documento": "04.895.728/0001-80", "pix_tipo": "CNPJ", "pix_chave": "04895728000180"}, timeout=30)
    print(a.status_code, a.text[:300])
    json.dump({"forn_id": a.json()["forn_id"], "linha_ok": l}, open("/tmp/i404.json", "w"))
else:
    c = json.load(open("/tmp/i404.json"))
    # pagamentos criados no TEST office são apagados pelo ui_setup_iter336_apoio.py clean (não há DELETE de pagamento)
    print("del", requests.delete(f"{API}/office/fornecedores/{c['forn_id']}", headers=OWN, timeout=30).status_code)
