# Iter271: todos os PDFs (relatório, revisão, pagamentos, PPP, conferência, parecer, motor) saem no modelo novo (faixa + ficha com CPF mascarado).
# Requer a conta TEST criada por ui_setup_iter270.py (lê o último /tmp/iter270_*.json). Os dados semeados aqui são apagados no fim (por id).
import glob
import hashlib
import hmac
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
_f = sorted(glob.glob("/tmp/iter270_*.json"), key=os.path.getmtime)
ST = json.load(open(_f[-1])) if _f else None
H = {"Authorization": f"Bearer {ST['tok']}"} if ST else {}
NOW = datetime.now(timezone.utc)
SUF = uuid.uuid4().hex[:6]


def _txt(pdf: bytes) -> str:
    p = f"/tmp/iter271_{uuid.uuid4().hex[:6]}.pdf"
    open(p, "wb").write(pdf)
    out = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
    os.remove(p)
    return out


def _check(r, faixa="RELATÓRIO PARA O CLIENTE"):
    assert r.status_code == 200, r.text[:300]
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"
    t = _txt(r.content)
    assert faixa in t.upper(), t[:600]
    assert "***" in t, "CPF mascarado ausente: " + t[:600]
    return t


@pytest.fixture(scope="module", autouse=True)
def seed():
    if not ST:
        pytest.skip("rode ui_setup_iter270.py antes")
    uid = ST["uid"]
    ids = {"pedido": f"sp_TEST271{SUF}_pag", "conf": f"conf_TEST271{SUF}", "ppp": f"ppp_TEST271{SUF}", "motor": f"mc_TEST271{SUF}"}
    DB.servico_pedidos.insert_one({"pedido_id": ids["pedido"], "user_id": uid, "slug": "pagamento-nao-recebido", "status": "pago", "paid_at": NOW,
                                   "created_at": NOW, "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
    DB.revisoes_consumidor.update_one({"user_id": uid}, {"$set": {"user_id": uid, "status": "pronto", "resultado": {
        "itens": [{"id": "h1", "hipotese": "TEST Atividade especial", "situacao": "indicio", "rotulo": "Pode aumentar", "motivo": "PPP com ruído", "trecho": "", "faltam": []}],
        "beneficio": "Aposentadoria por idade", "dib": "01/2020", "indicios": 1, "inconclusivo": False, "resumo": "TEST resumo revisão",
        "linha_juridica": "TEST linha jurídica", "proximos": []}}}, upsert=True)
    DB.pagamentos_consumidor.update_one({"user_id": uid}, {"$set": {"user_id": uid, "resultado": {
        "achados": [{"tipo": "a_menor", "texto": "TEST pago a menor em 02/2024"}], "periodo": "01/2024 a 03/2024", "resumo": "TEST resumo pagamentos",
        "beneficio": "Aposentadoria", "meses_lidos": 3, "descontos": [{"rubrica": "TEST Contribuição", "meses": 2, "total": 10.5}], "como_pedir": []}}}, upsert=True)
    DB.conferences.insert_one({"conf_id": ids["conf"], "user_id": uid, "created_at": NOW, "docs": ["cnis"], "status": "pronto",
                               "result": {"itens": [{"requisito": "TEST Carência", "situacao": "Cumprido"}], "resumo_cliente": "TEST resumo", "conclusao": "TEST conclusão"}})
    DB.ppp_analyses.insert_one({"ppp_id": ids["ppp"], "user_id": uid, "files": ["TEST_ppp.pdf"], "status": "liberado", "released_at": NOW, "created_at": NOW,
                                "parecer": "ANÁLISE TÉCNICA:\nTEST o PPP indica ruído acima do limite.\nCONCLUSÃO:\nTEST cabe pedir tempo especial."})
    src = DB.conferencias_motor.find_one({"saida": {"$exists": True, "$ne": None}}, {"_id": 0, "saida": 1, "docs": 1})
    if src:
        DB.conferencias_motor.insert_one({"motor_id": ids["motor"], "user_id": uid, "origem": "teste", "docs": src.get("docs") or ["cnis"],
                                          "falhas_leitura": [], "entrada": {}, "saida": src["saida"], "created_at": NOW})
    yield ids
    DB.servico_pedidos.delete_one({"pedido_id": ids["pedido"]})
    DB.conferences.delete_one({"conf_id": ids["conf"]})
    DB.ppp_analyses.delete_one({"ppp_id": ids["ppp"]})
    DB.conferencias_motor.delete_one({"motor_id": ids["motor"]})
    DB.relatorios.delete_many({"user_id": uid, "titulo": {"$regex": "^TEST_"}})


# Relatório genérico do serviço (POST /api/relatorio → PDF), linhas viram seções
def test_relatorio_pdf_novo():
    r = requests.post(f"{BASE_URL}/api/relatorio", headers=H, json={"titulo": "TEST_Relatório simulação", "servico": "Simulação",
                                                                     "linhas": ["RESULTADO:", "TEST linha um", "PRÓXIMOS PASSOS:", "TEST linha dois"]})
    assert r.status_code == 200
    t = _check(requests.get(f"{BASE_URL}/api/relatorio/{r.json()['rel_id']}/pdf", headers=H))
    assert "TEST linha um" in t and "TEST linha dois" in t


def test_relatorio_pdf_outro_usuario_404():
    r = requests.post(f"{BASE_URL}/api/relatorio", headers=H, json={"titulo": "TEST_Privado", "linhas": ["x"]})
    r2 = requests.get(f"{BASE_URL}/api/relatorio/{r.json()['rel_id']}/pdf", headers={"Authorization": f"Bearer {ST['tok2']}"})
    assert r2.status_code == 404


# Revisão do benefício (consumidor)
def test_revisao_pdf_novo():
    t = _check(requests.get(f"{BASE_URL}/api/revisao/consumidor/pdf", headers=H))
    assert "TEST Atividade especial" in t and "TEST linha jurídica" in t


# Pagamentos não recebidos (consumidor)
def test_pagamentos_pdf_novo():
    t = _check(requests.get(f"{BASE_URL}/api/pagamentos/consumidor/pdf", headers=H))
    assert "TEST pago a menor" in t and "TEST Contribuição" in t


def test_pagamentos_pdf_sem_pagamento_bloqueia():
    r = requests.get(f"{BASE_URL}/api/pagamentos/consumidor/pdf", headers={"Authorization": f"Bearer {ST['tok2']}"})
    assert r.status_code in (402, 403, 404)


# Parecer do PPP (link assinado)
def test_ppp_parecer_pdf_novo(seed):
    s = hmac.new(os.environ["JWT_SECRET"].encode(), f"ppp:{seed['ppp']}".encode(), hashlib.sha256).hexdigest()[:32]
    t = _check(requests.get(f"{BASE_URL}/api/ppp/{seed['ppp']}/parecer.pdf", params={"s": s}), "PARECER TÉCNICO")
    assert "ruído acima do limite" in t


def test_ppp_parecer_assinatura_errada_403(seed):
    assert requests.get(f"{BASE_URL}/api/ppp/{seed['ppp']}/parecer.pdf", params={"s": "x"}).status_code == 403


# Conferência de documentos: PDF e parecer em PDF
def test_conference_pdf_novo(seed):
    t = _check(requests.get(f"{BASE_URL}/api/conference/{seed['conf']}/pdf", headers=H))
    assert "TEST Carência" in t


def test_conference_parecer_pdf_novo(seed):
    t = _check(requests.get(f"{BASE_URL}/api/conference/{seed['conf']}/parecer", params={"formato": "pdf"}, headers=H), "PARECER TÉCNICO")
    assert "TEST conclusão" in t


def test_conference_parecer_docx_continua(seed):
    r = requests.get(f"{BASE_URL}/api/conference/{seed['conf']}/parecer", headers=H)
    assert r.status_code == 200 and r.content[:2] == b"PK"


# Conferência regra por regra (motor)
def test_motor_pdf_novo(seed):
    if not DB.conferencias_motor.find_one({"motor_id": seed["motor"]}):
        pytest.skip("sem saida de motor para copiar")
    t = _check(requests.get(f"{BASE_URL}/api/conferencia/motor/{seed['motor']}/pdf", headers=H))
    assert "regra por regra" in " ".join(t.lower().split())


# Conteúdo longo (mais de uma página num bloco) não pode cair no modelo antigo
@pytest.mark.parametrize("r", [
    {"titulo": "t", "achados": [{"nivel": "alerta", "texto": f"Ponto {i} " + "texto longo " * 20} for i in range(40)]},
    {"titulo": "t", "secoes": [{"titulo": "Parecer", "paragrafos": [f"Parágrafo {i} " + "palavra " * 60 for i in range(40)]}]},
    {"titulo": "t", "roteiro": [{"texto": f"passo {i} " + "x " * 80} for i in range(30)]},
], ids=["achados40", "secao_longa", "roteiro30"])
def test_gerar_conteudo_longo(r):
    import sys
    sys.path.insert(0, "/app/backend")
    import relatorio_pdf as R
    pdf = R.gerar(r, logo_png=None, nome_marca="A", cliente="X", cpf="12345678901", doc_id="#1", emissao="01/01/2026", descricao="", faixa="Relatório para o cliente")
    assert pdf[:4] == b"%PDF"
