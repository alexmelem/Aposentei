# Iter: PDFs no modelo Legal Design + FGTS (Infosimples) + eSocial resumo pelas URLs públicas. Dados TEST_ criados e removidos aqui.
import os
import random
import re
import subprocess
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
NOW = datetime.now(timezone.utc)
TOPO = "APOSENTEI! • LEGAL DESIGN & INTELIGÊNCIA PREVIDENCIÁRIA"


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


def _conta(rotulo):
    cpf = _cpf()
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": cpf, "nome": f"TEST_ {rotulo} Iter", "pin": "4826", "aceite": True})
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    return {"tok": j["session_token"], "uid": j["user"]["user_id"], "cpf": cpf}


def _h(c):
    return {"Authorization": f"Bearer {c['tok']}"}


def _txt(pdf: bytes) -> str:
    p = f"/tmp/itfg_{uuid.uuid4().hex[:6]}.pdf"
    open(p, "wb").write(pdf)
    out = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
    os.remove(p)
    return out


def _novo_modelo(r):
    assert r.status_code == 200, r.text[:300]
    assert r.headers["content-type"].startswith("application/pdf")
    t = _txt(r.content)
    norm = " ".join(t.split())
    assert TOPO in norm.upper(), norm[:400]
    m = re.findall(r"Página (\d+) de (\d+)", norm)
    assert m and m[0][0] == "1", norm[-400:]
    assert "Inteligência Previdenciária & Legal Design" in norm, norm[-400:]
    return norm


@pytest.fixture(scope="module")
def mundo():
    contas = {k: _conta(k) for k in ("contabil", "empresa", "escritorio")}
    ofs = {}
    for k, c in contas.items():
        r = requests.post(f"{BASE_URL}/api/offices", headers=_h(c), json={"name": f"TEST_ FGTS {k}", "kind": k})
        assert r.status_code == 200, r.text[:300]
        ofs[k] = r.json()["office_id"]
    ids = {"conf": f"conf_TESTfg{uuid.uuid4().hex[:6]}", "motor": f"mc_TESTfg{uuid.uuid4().hex[:6]}", "te": f"te_TESTfg{uuid.uuid4().hex[:6]}", "rel": []}
    uid = contas["contabil"]["uid"]
    DB.conferences.insert_one({"conf_id": ids["conf"], "user_id": uid, "created_at": NOW, "docs": ["cnis"], "status": "pronto",
                               "result": {"itens": [{"requisito": "TEST Carência", "situacao": "Cumprido"}], "resumo_cliente": "TEST resumo", "conclusao": "TEST conclusão"}})
    src = DB.conferencias_motor.find_one({"saida": {"$exists": True, "$ne": None}}, {"_id": 0, "saida": 1, "docs": 1})
    if src:
        DB.conferencias_motor.insert_one({"motor_id": ids["motor"], "user_id": uid, "origem": "teste", "docs": src.get("docs") or ["cnis"], "falhas_leitura": [], "entrada": {}, "saida": src["saida"], "created_at": NOW})
    te = DB.tempo_especial.find_one({"office_id": None, "resultado": {"$exists": True, "$ne": None}, "status": {"$in": ["pronto", "concluido", "liberado"]}}, {"_id": 0})
    if te:
        DB.tempo_especial.insert_one({**te, "te_id": ids["te"], "user_id": uid, "office_id": None, "arquivos": [], "files": []})
    yield {"c": contas, "o": ofs, "ids": ids}
    DB.conferences.delete_one({"conf_id": ids["conf"]})
    DB.conferencias_motor.delete_one({"motor_id": ids["motor"]})
    DB.tempo_especial.delete_one({"te_id": ids["te"]})
    for rid in ids["rel"]:
        DB.relatorios.delete_one({"rel_id": rid})
    for k, oid in ofs.items():
        DB.subscriptions.delete_many({"office_id": oid, "TEST_iter": True})
        DB.fgts_consultas.delete_many({"office_id": oid})
        DB.office_members.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for c in contas.values():
        DB.users.delete_one({"user_id": c["uid"]})
        DB.user_sessions.delete_many({"user_id": c["uid"]})


# ---------- PDFs no novo modelo
def test_relatorio_generico_pdf(mundo):
    c = mundo["c"]["contabil"]
    r = requests.post(f"{BASE_URL}/api/relatorio", headers=_h(c), json={"titulo": "TEST_Relatório FGTS iter", "servico": "Simulação", "linhas": ["RESULTADO:", "TEST linha um", "PRÓXIMOS PASSOS:", "TEST linha dois"]})
    assert r.status_code == 200, r.text
    mundo["ids"]["rel"].append(r.json()["rel_id"])
    t = _novo_modelo(requests.get(f"{BASE_URL}/api/relatorio/{r.json()['rel_id']}/pdf", headers=_h(c)))
    assert "TEST linha um" in t


def test_relatorio_pdf_de_outro_usuario_404(mundo):
    rid = mundo["ids"]["rel"][0] if mundo["ids"]["rel"] else pytest.skip("sem relatório")
    r = requests.get(f"{BASE_URL}/api/relatorio/{rid}/pdf", headers=_h(mundo["c"]["empresa"]))
    assert r.status_code == 404


def test_conference_pdf(mundo):
    t = _novo_modelo(requests.get(f"{BASE_URL}/api/conference/{mundo['ids']['conf']}/pdf", headers=_h(mundo["c"]["contabil"])))
    assert "TEST Carência" in t


def test_conference_parecer_pdf(mundo):
    _novo_modelo(requests.get(f"{BASE_URL}/api/conference/{mundo['ids']['conf']}/parecer", params={"formato": "pdf"}, headers=_h(mundo["c"]["contabil"])))


def test_motor_pdf(mundo):
    if not DB.conferencias_motor.find_one({"motor_id": mundo["ids"]["motor"]}):
        pytest.skip("sem saída de motor para copiar")
    _novo_modelo(requests.get(f"{BASE_URL}/api/conferencia/motor/{mundo['ids']['motor']}/pdf", headers=_h(mundo["c"]["contabil"])))


def test_tempo_especial_pdf(mundo):
    if not DB.tempo_especial.find_one({"te_id": mundo["ids"]["te"]}):
        pytest.skip("sem tempo especial pronto para copiar")
    _novo_modelo(requests.get(f"{BASE_URL}/api/tempo-especial/consumidor/{mundo['ids']['te']}/pdf", headers=_h(mundo["c"]["contabil"]), timeout=120))


def test_revisao_e_pagamentos_consumidor_pdf(mundo):
    c = mundo["c"]["empresa"]
    uid = c["uid"]
    DB.revisoes_consumidor.insert_one({"user_id": uid, "status": "pronto", "resultado": {
        "itens": [{"id": "h1", "hipotese": "TEST Atividade especial", "situacao": "indicio", "rotulo": "Pode aumentar", "motivo": "PPP com ruído", "trecho": "", "faltam": []}],
        "beneficio": "Aposentadoria por idade", "dib": "01/2020", "indicios": 1, "inconclusivo": False, "resumo": "TEST resumo revisão", "linha_juridica": "TEST linha", "proximos": []}})
    DB.pagamentos_consumidor.insert_one({"user_id": uid, "resultado": {"achados": [{"tipo": "a_menor", "texto": "TEST pago a menor em 02/2024"}], "periodo": "01/2024 a 03/2024",
                                         "resumo": "TEST resumo pagamentos", "beneficio": "Aposentadoria", "meses_lidos": 3, "descontos": [{"rubrica": "TEST Contribuição", "meses": 2, "total": 10.5}], "como_pedir": []}})
    for slug in ("revisao-beneficio", "pagamento-nao-recebido"):
        DB.servico_pedidos.insert_one({"pedido_id": f"sp_TESTfg{uuid.uuid4().hex[:6]}", "user_id": uid, "slug": slug, "status": "pago", "paid_at": NOW, "created_at": NOW, "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
    try:
        _novo_modelo(requests.get(f"{BASE_URL}/api/revisao/consumidor/pdf", headers=_h(c)))
        _novo_modelo(requests.get(f"{BASE_URL}/api/pagamentos/consumidor/pdf", headers=_h(c)))
    finally:
        DB.revisoes_consumidor.delete_many({"user_id": uid})
        DB.pagamentos_consumidor.delete_many({"user_id": uid})
        DB.servico_pedidos.delete_many({"user_id": uid, "teste_sem_cobranca": True})


# ---------- FGTS (Infosimples)
def test_fgts_escritorio_403(mundo):
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["escritorio"]), json={"tipo": "crf", "cnpj": "12345678000190"})
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "ES-01"
    assert requests.get(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["escritorio"])).status_code == 403


def test_fgts_sem_login_401():
    assert requests.get(f"{BASE_URL}/api/office/fgts/consultas").status_code == 401


def test_fgts_lista_configurado_false(mundo):
    for k in ("contabil", "empresa"):
        r = requests.get(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"][k]))
        assert r.status_code == 200, r.text
        assert r.json()["configurado"] is False and r.json()["consultas"] == []


def test_fgts_fg01_crf_sem_cnpj(mundo):
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["contabil"]), json={"tipo": "crf"})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FG-01"


@pytest.mark.parametrize("tipo", ["guias", "guia_rapida"])
def test_fgts_fg02_guias_sem_login(mundo, tipo):
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["empresa"]), json={"tipo": tipo, "cnpj": "12345678000190", "login_cpf": "52998224725"})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FG-02"


def test_fgts_pydantic_invalidos(mundo):
    h = _h(mundo["c"]["contabil"])
    for body in ({"tipo": "xpto", "cnpj": "12345678000190"}, {"tipo": "crf", "cnpj": "123"}, {"tipo": "guias", "periodo": "202613", "login_cpf": "52998224725", "login_senha": "x"}):
        assert requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=h, json=body).status_code == 422, body


def test_fgts_previa_sem_plano_402(mundo):
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["contabil"]), json={"tipo": "crf", "cnpj": "12345678000190"})
    assert r.status_code == 402 and r.json()["detail"]["codigo"] == "PL-01"


def test_fgts_previa_e_confirmar_503_com_plano(mundo):
    plano = {"contabil": "ilim_contador", "empresa": "ilim_empresa"}
    for k in ("contabil", "empresa"):
        DB.subscriptions.insert_one({"office_id": mundo["o"][k], "user_id": mundo["c"][k]["uid"], "plano": plano[k], "ilimitado": True, "status": "ativa", "TEST_iter": True, "created_at": NOW})
    h = _h(mundo["c"]["contabil"])
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=h, json={"tipo": "crf", "cnpj": "12345678000190"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["previa"] is True and j["configurado"] is False and j["tipo"] == "crf"
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=_h(mundo["c"]["empresa"]), json={"tipo": "guias", "periodo": "202612", "login_cpf": "52998224725", "login_senha": "TEST_x"})
    assert r.status_code == 200 and r.json()["previa"] is True
    r = requests.post(f"{BASE_URL}/api/office/fgts/consultas", headers=h, json={"tipo": "crf", "cnpj": "12345678000190", "confirmar": True})
    assert r.status_code == 503, r.text
    d = r.json()["detail"]
    assert d["codigo"] == "FG-03" and "configurada" in d["texto"]
    # nada consultado nem cobrado
    assert DB.fgts_consultas.count_documents({"office_id": mundo["o"]["contabil"]}) == 0
    assert not (DB.franquia_mes.find_one({"office_id": mundo["o"]["contabil"]}) or {}).get("uc")


# ---------- eSocial resumo
def test_esocial_resumo(mundo):
    for k in ("contabil", "empresa"):
        r = requests.get(f"{BASE_URL}/api/office/esocial/resumo", headers=_h(mundo["c"][k]))
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["configurado"] is True and j["eventos"] == [] and j["certificados"] == []
    assert requests.get(f"{BASE_URL}/api/office/esocial/resumo", headers=_h(mundo["c"]["escritorio"])).status_code == 403
