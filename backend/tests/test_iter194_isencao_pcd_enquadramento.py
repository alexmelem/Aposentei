"""Iter194: isenção de IR (exigências: malha/intimação/prazo + retificadoras + PDF), planejamento (PCD nao_sei com grau estimado, PPP misto,
esquema com tabela_titulo sem 'instrucao') e retestes da 193 no enquadramento (ICMS 7% padrão, ISS 0, sublimite 3,6 mi, vírgula, leitura IA que falha não cobra).
Só dados TEST_, apagados por id. Não cria cobrança real. Rode este arquivo sozinho."""
import asyncio
import os
import sys
import uuid
from datetime import date, timedelta

import pytest
import requests
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402
import server as S  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
LOOP = asyncio.new_event_loop()
HOJE = date.today()
E = {}
C = {"rids": [], "fake_offices": []}
ISE = {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "2022-03-15",
       "linhas": [{"ano": 2022, "ir_retido": 6000, "rendimento": 60000, "decimo_terceiro": 5000, "ir_13": 400}, {"ano": 2023, "ir_retido": 7000}, {"ano": 2024, "ir_retido": 7200}]}
PLAN = {"cliente": "TEST_ Empresario 194", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim"}
L1 = {"empresa": "TEST_ A", "inicio": "1995-01-01", "fim": "2005-12-31", "funcao": "soldador", "especial": "sim"}
L2 = {"empresa": "TEST_ B", "inicio": "2006-01-01", "fim": "2015-12-31", "funcao": "soldador", "especial": "sim"}
ENQ = {"empresa": "TEST_ 194", "atividade": "comercio", "regime_atual": "simples", "receita_12m": 2000000, "folha_12m": 200000}


def run(c):
    return LOOP.run_until_complete(c)


def textos(r):
    return " | ".join(a["texto"] for a in r["achados"])


def bloco(r, titulo):
    return next((b for b in r.get("blocos") or [] if b["titulo"] == titulo), None)


def custo(r, prefixo):
    return next(i["valor"] for i in bloco(r, "Comparação dos regimes (12 meses)")["itens"] if i["rotulo"].startswith(prefixo))


def ap(r):
    return next(x["valor"] for x in r["resumo"] if x["rotulo"] == "Aposenta em")


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    for oid in C["fake_offices"]:
        for c in ("subscriptions", "consumos", "motor_leituras"):
            DB[c].delete_many({"office_id": oid})
    LOOP.close()


# ---- Isenção de IR: esquema e exigências
def test_esquema_isencao_ir_api():
    r = requests.get(f"{BASE}/motores/isencao-ir-doenca-grave/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    cs = {c["id"]: c for c in r.json()["campos"]}
    assert [o["v"] for o in cs["situacao_receita"]["opcoes"]] == ["normal", "malha", "intimacao"]
    assert cs["prazo_exigencia"]["tipo"] == "data"


def test_isencao_normal_tem_exigencias_e_retificadoras():
    r = M.rodar("isencao_ir", ISE, HOJE)
    b = bloco(r, "Exigências da Receita e do INSS")
    assert b, [x["titulo"] for x in r["blocos"]]
    rot = [i["rotulo"] for i in b["itens"]]
    assert rot == ["Laudo", "Para cada ano retificado", "Pedido no INSS", "Se a Receita discordar"], rot
    assert "30 dias" in b["itens"][-1]["valor"]
    assert all(bloco(r, f"Retificadora {a + 1} (ano-calendário {a})") for a in (2022, 2023, 2024))
    assert r["achados"][0]["nivel"] == "ok"


def test_isencao_malha_caminho_ecac():
    r = M.rodar("isencao_ir", {**ISE, "situacao_receita": "malha"}, HOJE)
    b = bloco(r, "Exigências da Receita e do INSS")
    assert b["itens"][0]["rotulo"] == "Situação" and "e-CAC" in b["itens"][0]["valor"] and "malha" in b["itens"][0]["valor"]
    assert r["achados"][0]["nivel"] == "alerta" and "Exigência da Receita" in r["achados"][0]["texto"]


@pytest.mark.parametrize("dias,nivel", [(3, "erro"), (5, "erro"), (6, "alerta"), (-2, "erro")])
def test_isencao_intimacao_prazo(dias, nivel):
    pz = HOJE + timedelta(days=dias)
    r = M.rodar("isencao_ir", {**ISE, "situacao_receita": "intimacao", "prazo_exigencia": pz.isoformat()}, HOJE)
    a0 = r["achados"][0]
    assert a0["nivel"] == nivel and pz.strftime("%d/%m/%Y") in a0["texto"], a0
    sit = bloco(r, "Exigências da Receita e do INSS")["itens"][0]["valor"]
    assert ("vencido" in sit) if dias < 0 else (f"faltam {dias} dias" in sit), sit


def test_isencao_api_admin_intimacao_e_pdf():
    pz = (HOJE + timedelta(days=3)).isoformat()
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave", headers=E["adm"], timeout=60,
                      json={"dados": {**ISE, "situacao_receita": "intimacao", "prazo_exigencia": pz}})
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    assert j["achados"][0]["nivel"] == "erro"
    assert bloco(j, "Exigências da Receita e do INSS") and bloco(j, "Retificadora 2024 (ano-calendário 2023)")
    p = requests.get(f"{BASE}/motores/resultado/{j['rid']}/pdf", headers=E["adm"], timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF" and len(p.content) > 2000, (p.status_code, p.text[:200])


# ---- Planejamento: esquema, PCD e PPP misto
def test_esquema_planejamento_api():
    r = requests.get(f"{BASE}/motores/planejamento-empresario/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("tabela_titulo") == "Seus empregos" and "instrucao" not in j
    cs = {c["id"]: c for c in j["campos"]}
    assert [o["v"] for o in cs["pcd"]["opcoes"]] == ["nao", "leve", "moderada", "grave", "nao_sei"]
    assert all(len(o["r"]) > 25 for o in cs["pcd"]["opcoes"][1:]), "critérios no texto"
    for k in ("pcd_cuidados", "pcd_locomocao", "pcd_trabalho"):
        assert [o["v"] for o in cs[k]["opcoes"]] == ["sozinho", "adaptacao", "ajuda", "depende"], k


@pytest.mark.parametrize("resp,grau", [(("adaptacao", "ajuda", "adaptacao"), "moderada"), (("depende", "ajuda", "ajuda"), "grave"), (("sozinho", "adaptacao", "sozinho"), "leve")])
def test_pcd_nao_sei_estimado(resp, grau):
    d = {**PLAN, "pcd": "nao_sei", "pcd_laudo": "2010-01-01", **dict(zip(("pcd_cuidados", "pcd_locomocao", "pcd_trabalho"), resp))}
    r = M.rodar("planejamento", d, HOJE)
    t = textos(r)
    assert f"Grau estimado pelas suas respostas: {grau}" in t, t
    assert f"Pessoa com deficiência" in t


def test_pcd_nao_sei_entra_no_calculo_igual_ao_grau():
    est = M.rodar("planejamento", {**PLAN, "pcd": "nao_sei", "pcd_laudo": "2010-01-01", "pcd_cuidados": "adaptacao", "pcd_locomocao": "ajuda", "pcd_trabalho": "adaptacao"}, HOJE)
    mod = M.rodar("planejamento", {**PLAN, "pcd": "moderada", "pcd_laudo": "2010-01-01"}, HOJE)
    base = M.rodar("planejamento", PLAN, HOJE)
    assert ap(est) == ap(mod) != ap(base), (ap(est), ap(mod), ap(base))
    assert "Grau estimado" not in textos(mod)


def test_ppp_misto_usa_so_vinculo_com_ppp():
    so1 = M.rodar("planejamento", {**PLAN, "linhas": [{**L1, "ppp": "enviar"}]}, HOJE)
    misto = M.rodar("planejamento", {**PLAN, "linhas": [{**L1, "ppp": "enviar"}, {**L2, "ppp": "sem"}]}, HOJE)
    ambos = M.rodar("planejamento", {**PLAN, "linhas": [{**L1, "ppp": "enviar"}, {**L2, "ppp": "enviar"}]}, HOJE)
    assert ap(misto) == ap(so1) != ap(ambos), (ap(misto), ap(so1), ap(ambos))
    assert "Ressalva" in textos(misto) and "Ressalva" not in textos(so1)


# ---- Retestes 193: enquadramento
def _v(s):
    return float(s.split(" no ano")[0].replace("R$", "").replace(".", "").replace(",", ".").strip())


def test_comercio_sem_icms_usa_7_e_simples_mais_barato():
    r = M.rodar("enquadramento", ENQ, HOJE)
    prem = custo(r, "Premissas")
    assert "ICMS de 7,00%" in prem, prem
    assert _v(custo(r, "Simples")) < _v(custo(r, "Lucro Presumido")), (custo(r, "Simples"), custo(r, "Lucro Presumido"))
    assert "menor custo" in next(i["rotulo"] for i in bloco(r, "Comparação dos regimes (12 meses)")["itens"] if i["rotulo"].startswith("Simples"))


def test_iss_zero_informado_vale_zero():
    z = M.rodar("enquadramento", {**ENQ, "atividade": "servico_iii", "iss_municipal": 0}, HOJE)
    n = M.rodar("enquadramento", {**ENQ, "atividade": "servico_iii"}, HOJE)
    assert "ISS de 0,00%" in custo(z, "Premissas") and "ISS de 5,00%" in custo(n, "Premissas")
    assert round(_v(custo(n, "Lucro Presumido")) - _v(custo(z, "Lucro Presumido"))) == 100000


def test_acima_sublimite_simples_soma_iss():
    d = {**ENQ, "atividade": "servico_iii", "receita_12m": 4000000, "folha_12m": 1000000}
    c5 = _v(custo(M.rodar("enquadramento", {**d, "iss_municipal": 5}, HOJE), "Simples"))
    c0 = _v(custo(M.rodar("enquadramento", {**d, "iss_municipal": 0}, HOJE), "Simples"))
    assert round(c5 - c0) == 200000, (c5, c0)
    b = M.rodar("enquadramento", {**ENQ, "receita_12m": 3000000}, HOJE)
    b2 = M.rodar("enquadramento", {**ENQ, "receita_12m": 3000000, "icms_efetivo": 1}, HOJE)
    assert _v(custo(b, "Simples")) == _v(custo(b2, "Simples")), "abaixo de 3,6 mi o ICMS fica no DAS"


def test_aliquota_notas_com_virgula():
    r = M.rodar("enquadramento", {**ENQ, "atividade": "servico_iii", "iss_municipal": 5,
                                  "linhas": [{"numero": "1", "valor": 1000, "aliquota": 2.5}, {"numero": "2", "valor": 1000, "aliquota": 7.25}]}, HOJE)
    t = textos(r)
    assert "nº 1 (2,5%)" in t and "nº 2 (7,25%)" in t, t


def test_leitura_ia_falha_nao_cobra():
    oid = f"TEST_off194_{uuid.uuid4().hex[:8]}"
    C["fake_offices"].append(oid)
    DB.subscriptions.insert_one({"office_id": oid, "sub_id": f"TEST_sub_{oid}", "ilimitado": True, "status": "ativa", "plano": "ilim_escritorio"})
    orig = S._analyze_image_ai

    async def falha(*a, **k):
        raise RuntimeError("TEST_ falha IA")
    S._analyze_image_ai = falha
    try:
        with pytest.raises(HTTPException) as ei:
            run(S._motor_ler("conferencia-enquadramento", [(b"TEST_" + uuid.uuid4().hex.encode(), "image/png")], {"office_id": oid}))
        assert ei.value.status_code == 502
    finally:
        S._analyze_image_ai = orig
    assert run(S._cob.creditos_usados_mes(S.db, oid)) == 0
    assert DB.consumos.count_documents({"office_id": oid}) == 0
