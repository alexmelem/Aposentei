"""Iter148: leitura REAL com IA (Emergent LLM) dos documentos do consumidor:
simulador por CNIS+CTPS (sem data fim -> última contribuição, média, divergências, requerimento PDF),
revisão do benefício (12 hipóteses + PDF) e pagamento não recebido (mês faltando, desconto associativo + PDF).
Só pedidos plantados (nunca Asaas). Rode com -n 0."""
import io
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
CRIADOS = {"users": [], "pedidos": [], "docs": []}
EST = {}
T = 180


def pdf(linhas):
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 810
    for ln in linhas:
        if y < 40:
            c.showPage()
            y = 810
        c.setFont("Helvetica", 8)
        c.drawString(30, y, ln)
        y -= 11
    c.save()
    return b.getvalue()


def meses(ini_m, ini_a, fim_m, fim_a):
    m, a = ini_m, ini_a
    while (a, m) <= (fim_a, fim_m):
        yield f"{m:02d}/{a}"
        m += 1
        if m == 13:
            m, a = 1, a + 1


def cnis_pdf():
    L = ["INSS - CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS", "Extrato Previdenciario",
         "Nome: TEST MARIA DA SILVA   NIT: 123.45678.90-1   CPF: 000.000.000-00", "Data de nascimento: 10/05/1968   Sexo: Feminino", "",
         "Seq 1  Empregador: ALFA INDUSTRIA LTDA  CNPJ 11.111.111/0001-11  Data Inicio: 01/03/2001  Data Fim: 30/06/2004",
         "Remuneracoes:"]
    L += [f"   Competencia {c}  Remuneracao 2.000,00" for c in meses(3, 2001, 6, 2004)]
    L += ["", "Seq 2  Empregador: BETA COMERCIO LTDA  CNPJ 22.222.222/0001-22  Data Inicio: 01/08/2012  Data Fim: (sem data fim)  Ult. Remun.: 12/2015",
          "Remuneracoes:"]
    L += [f"   Competencia {c}  Remuneracao 3.000,00" for c in meses(8, 2012, 12, 2015)]
    return pdf(L)


def ctps_pdf():
    return pdf(["CARTEIRA DE TRABALHO DIGITAL - CONTRATOS DE TRABALHO", "Nome: TEST MARIA DA SILVA   CPF: 000.000.000-00", "",
                "Contrato 1: ALFA INDUSTRIA LTDA - Admissao: 01/03/2001 - Desligamento: 30/06/2004 - Cargo: Auxiliar",
                "Contrato 2: BETA COMERCIO LTDA - Admissao: 01/08/2012 - Desligamento: 31/12/2015 - Cargo: Vendedora",
                "Contrato 3: GAMA SERVICOS LTDA - Admissao: 01/01/2018 - Desligamento: 31/12/2019 - Cargo: Atendente",
                "Observacao: documento de teste sintetico gerado para conferencia automatizada do aplicativo."])


def carta_pdf():
    return pdf(["INSTITUTO NACIONAL DO SEGURO SOCIAL - CARTA DE CONCESSAO", "Segurado: TEST MARIA DA SILVA  CPF 000.000.000-00",
                "Beneficio: 41 - Aposentadoria por Idade  NB 123.456.789-0", "DIB: 01/06/2020   DIP: 01/06/2020",
                "Renda Mensal Inicial (RMI): R$ 1.045,00   Salario de beneficio: R$ 1.045,00", "Tempo de contribuicao considerado: 15 anos 0 meses",
                "Periodo basico de calculo: 07/1994 a 05/2020. Salarios de contribuicao considerados conforme CNIS.",
                "Coeficiente: 60% + 2% por ano acima de 15 anos. Fator previdenciario: nao aplicado."])


def extrato_pdf():
    L = ["INSS - HISTORICO DE CREDITOS (HISCRE)", "Beneficio: 41 - Aposentadoria por Idade  NB 123.456.789-0  Titular: TEST MARIA DA SILVA", ""]
    for c in ["01/2025", "02/2025", "03/2025", "05/2025", "06/2025"]:
        L.append(f"Competencia {c}  MR VALOR BENEFICIO 2.000,00  Liquido 2.000,00")
    L[3] = "Competencia 01/2025  MR VALOR BENEFICIO 2.000,00  Desconto: CONTRIB ASSOC ABCD 45,00  Liquido 1.955,00"
    L.append("Observacao: extrato sintetico de teste; nao ha registro de credito na competencia 04/2025.")
    return pdf(L)


def enviar(kind, nome, data):
    r = requests.post(f"{BASE}/upload", headers=EST["h"], files={"file": (nome, data, "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])
    return r.json()


def plantar(slug):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": EST["uid"], "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX",
                                   "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    CRIADOS["pedidos"].append(pid)


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it148_{SUF}@exemplo.com", "password": "Teste123!", "name": "TEST It148 Maria", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    EST["uid"] = r.json()["user"]["user_id"]
    EST["h"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    CRIADOS["users"].append(EST["uid"])
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": CRIADOS["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": CRIADOS["docs"]}})
    for c in ("simulacoes", "user_sessions", "notifications", "revisoes_consumidor", "pagamentos_consumidor"):
        DB[c].delete_many({"user_id": EST["uid"]})
    DB.users.delete_one({"user_id": EST["uid"]})


# ---- Simulador alimentado por CNIS + CTPS (IA real)
def test_simulacao_documentos_cnis_ctps():
    plantar("simulacao-beneficio")
    enviar("cnis", "cnis_test.pdf", cnis_pdf())
    enviar("ctps", "ctps_test.pdf", ctps_pdf())
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=EST["h"], timeout=T)
    assert r.status_code == 200, r.text
    j = r.json()
    EST["sim"] = j
    print("TEMPO", j["tempo"].get("cnis"), j["tempo"].get("com_carteira"), j["tempo"].get("media_centavos"))
    print("VINC", [(v.get("empregador"), v.get("fim"), v.get("ultima"), v.get("fonte_fim")) for v in j["tempo"].get("vinculos_cnis", [])])
    print("DIV", [(d["tipo"], d["empregador"]) for d in j["divergencias"]])
    assert j["nascimento"] == "1968-05-10"
    assert j["tem_ctps"] is True
    beta = [v for v in j["tempo"]["vinculos_cnis"] if "BETA" in v["empregador"].upper()]
    assert beta and beta[0]["fonte_fim"] == "ultima_contribuicao", j["tempo"]["vinculos_cnis"]
    # Alfa 40 meses + Beta 08/2012..12/2015 = 41 meses
    assert 78 <= j["tempo"]["cnis"]["tc"] <= 84, j["tempo"]["cnis"]
    assert j["tempo"]["com_carteira"]["tc"] > j["tempo"]["cnis"]["tc"]
    med = j["tempo"]["media_centavos"]
    assert med and 200000 <= med <= 300000, med
    assert any(d["tipo"] == "ausente_cnis" and "GAMA" in d["empregador"].upper() for d in j["divergencias"]), j["divergencias"]


def test_simulacao_requerimento_pdf():
    if "sim" not in EST:
        pytest.skip("leitura não feita")
    r = requests.get(f"{BASE}/simulacao/consumidor/requerimento", headers=EST["h"], timeout=60)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"


# ---- Revisão do benefício (IA real)
def test_revisao_analisar_e_pdf():
    plantar("revisao-beneficio")
    enviar("carta_inss", "carta_test.pdf", carta_pdf())
    # Iter149: POST responde rápido {status: processando}; a tela consulta GET /ultima até pronto|erro
    t0 = time.time()
    r = requests.post(f"{BASE}/revisao/consumidor/analisar", headers=EST["h"], timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "processando", r.json()
    print("POST levou", round(time.time() - t0, 1), "s")
    assert time.time() - t0 < 15
    # segundo POST enquanto processa não dispara outro job
    r2 = requests.post(f"{BASE}/revisao/consumidor/analisar", headers=EST["h"], timeout=30)
    assert r2.status_code == 200 and r2.json()["status"] == "processando", r2.text
    g = requests.get(f"{BASE}/revisao/consumidor/ultima", headers=EST["h"], timeout=30).json()
    assert g["status"] == "processando", g
    j = {}
    for _ in range(60):
        time.sleep(4)
        j = requests.get(f"{BASE}/revisao/consumidor/ultima", headers=EST["h"], timeout=30).json()
        if j.get("status") in ("pronto", "erro"):
            break
    print("POLL total", round(time.time() - t0, 1), "s", j.get("status"), j.get("erro"))
    assert j.get("status") == "pronto", j
    print("REV", j["resumo"], j["indicios"], [(x["id"], x["situacao"]) for x in j["itens"]])
    assert len(j["itens"]) == 12
    assert all(x["situacao"] in ("indicio", "sem_indicio", "precisa_documento") for x in j["itens"])
    p = requests.get(f"{BASE}/revisao/consumidor/pdf", headers=EST["h"], timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:300]


# ---- Pagamento não recebido (IA real)
def test_pagamentos_analisar_e_pdf():
    plantar("pagamento-nao-recebido")
    enviar("extrato_pagamento", "hiscre_test.pdf", extrato_pdf())
    r = requests.post(f"{BASE}/pagamentos/consumidor/analisar", headers=EST["h"], timeout=T)
    assert r.status_code == 200, r.text
    j = r.json()
    print("PAG", j.get("resumo"), j.get("contagem"), [(a["tipo"], a["competencia"]) for a in j["achados"]])
    tipos = {(a["tipo"], a["competencia"]) for a in j["achados"]}
    assert any(t == "sem_pagamento" and "04/2025" in c for t, c in tipos), tipos
    assert any(t == "desconto" for t, _ in tipos), tipos
    # FIX 6 (iter149): valores em formato brasileiro (R$ 45,00), nunca R$ 45.00
    txt = " | ".join(a.get("texto", "") for a in j["achados"])
    print("PAG TEXTOS", txt)
    assert "45.00" not in txt and "45,00" in txt, txt
    p = requests.get(f"{BASE}/pagamentos/consumidor/pdf", headers=EST["h"], timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
