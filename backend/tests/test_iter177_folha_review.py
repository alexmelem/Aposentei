"""Iter 177 review (T1): informe de rendimentos, planilha modelo, plano de contas, recibo de envio e afastamento INSS — casos de borda."""
import datetime as dt
import io
import sys
from pathlib import Path

import openpyxl
import pypdf
import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["c"] = _office("contabil")
    S["o"] = _office("contabil")  # outro escritório (isolamento)
    yield
    for k in ("c", "o"):
        o = S[k]
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos", "subscriptions", "offices", "office_members", "credit_grants"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})


def H(k="c"):
    return S[k]["h"]


def T():
    return {"token": S["c"]["tok"]}


def U(p):
    return f"{BASE}/folha/empresas/{S['eid']}{p}"


def txt(pdf_bytes):
    return "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(pdf_bytes)).pages)


def _func(nome, sal, **kw):
    r = requests.post(U("/funcionarios"), json={"nome": nome, "admissao": "2024-01-02", "salario": sal, **kw}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["func_id"]


def _fechar(comp):
    requests.put(U(f"/competencias/{comp}"), json={"lancamentos": {}}, headers=H(), timeout=30)
    r = requests.post(U(f"/competencias/{comp}/status"), params={"status": "fechada"}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text


# Setup empresa
def test_empresa():
    r = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Rev177", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    S["eid"] = r.json()["empresa_id"]


# Planilha modelo: abas, colunas e importação da própria planilha
def test_modelo_e_importar():
    r = requests.get(f"{BASE}/folha/modelo-planilha", params=T(), timeout=30)
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Folha", "Como preencher"]
    cab = [c.value for c in wb["Folha"][1]]
    assert cab[:5] == ["nome", "cpf", "cargo", "admissao", "salario"]
    files = {"file": ("modelo.xlsx", r.content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    imp = requests.post(U("/importar"), data={"competencia": "2026-05"}, files=files, headers=H(), timeout=30)
    assert imp.status_code == 200, imp.text
    j = imp.json()
    assert j.get("criados") == 1 and not j.get("erros"), j
    c = requests.get(U("/competencias/2026-05"), headers=H(), timeout=30).json()
    l = next(x for x in c["calculo"]["linhas"] if x["nome"] == "Maria da Silva")
    S["fid_modelo"] = l["func_id"]
    prov = dict(l["proventos"])
    assert prov.get("Horas extras") and prov.get("Outros proventos") == 150, l
    assert dict(l["descontos"]).get("Faltas"), l


def test_modelo_sem_auth():
    assert requests.get(f"{BASE}/folha/modelo-planilha", timeout=30).status_code in (401, 403)


# Informe: férias (abono isento), repetir emissão não duplica, 13º 1ª parcela só, rescisão
def test_informe_eventos():
    fid = _func("TEST_ Bia", 3000)
    S["fid"] = fid
    for m in ("01", "02", "03"):
        _fechar(f"2026-{m}")
    base = requests.get(U(f"/funcionarios/{fid}/informe"), params={"ano": 2026}, headers=H(), timeout=30).json()
    assert base["tributaveis"] == 9000 and len(base["meses_sem_folha"]) == 9, base
    fp = {"inicio": "2026-07-01", "dias": 30, "abono": "true", "pdf": "true", **T()}
    for _ in range(2):  # repetir a emissão não duplica
        assert requests.get(U(f"/funcionarios/{fid}/ferias"), params=fp, timeout=30).status_code == 200
    i = requests.get(U(f"/funcionarios/{fid}/informe"), params={"ano": 2026}, headers=H(), timeout=30).json()
    # 20 dias de gozo = 2000 + 1/3 = 666.67 ; abono 10 dias + 1/3 = 1333.33 isento
    assert i["tributaveis"] == pytest.approx(9000 + 2666.67, abs=0.02), i
    assert i["isentos"] == pytest.approx(1333.33, abs=0.02), i
    # 13º só 1ª parcela: entra como 13º bruto sem desconto
    assert requests.get(U(f"/funcionarios/{fid}/decimo"), params={"ano": 2026, "parcela": 1, "pdf": "true", **T()}, timeout=30).status_code == 200
    i = requests.get(U(f"/funcionarios/{fid}/informe"), params={"ano": 2026}, headers=H(), timeout=30).json()
    assert i["decimo_bruto"] == 1500 and i["decimo_inss"] == 0 and i["decimo_irrf"] == 0, i
    n = seed.db.folha_eventos.count_documents({"office_id": S["c"]["oid"], "func_id": fid})
    assert n == 2, n


def test_informe_rescisao():
    fid = S["fid"]
    r = requests.get(U(f"/funcionarios/{fid}/rescisao"), params={"data": "2026-09-15", "motivo": "sem_justa_causa", "aviso_indenizado": "true",
                                                                 "adiantamento_13": 1500, "pdf": "true", **T()}, timeout=30)
    assert r.status_code == 200, r.text
    i = requests.get(U(f"/funcionarios/{fid}/informe"), params={"ano": 2026}, headers=H(), timeout=30).json()
    assert i["tributaveis"] == pytest.approx(9000 + 2666.67 + 1500, abs=0.05), i  # saldo 15 dias
    assert i["isentos"] > 1333.34, i  # aviso + férias indenizadas
    assert i["decimo_bruto"] > 1500 and i["decimo_liquido"] == pytest.approx(i["decimo_bruto"] - i["decimo_inss"], abs=0.01), i
    pdf = requests.get(U(f"/funcionarios/{fid}/informe"), params={"ano": 2026, "pdf": "true", **T()}, timeout=30)
    t = txt(pdf.content)
    for s in ("Fonte pagadora", "Pessoa física beneficiária", "Rendimentos isentos", "tributação exclusiva", "Informações complementares", "Responsável"):
        assert s in t, s


def test_informes_todos_e_ano_invalido():
    r = requests.get(U("/informes/2026"), params=T(), timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert "TEST_ Bia" in txt(r.content)
    assert requests.get(U("/informes/1999"), params=T(), timeout=30).status_code == 400
    assert requests.get(U(f"/funcionarios/{S['fid']}/informe"), params={"ano": 1999}, headers=H(), timeout=30).status_code == 422


def test_isolamento_outro_escritorio():
    assert requests.get(U(f"/funcionarios/{S['fid']}/informe"), params={"ano": 2026}, headers=H("o"), timeout=30).status_code in (403, 404)
    assert requests.get(U("/plano-contas"), headers=H("o"), timeout=30).status_code in (403, 404)
    assert requests.post(U(f"/funcionarios/{S['fid']}/afastamentos"), json={"tipo": "outro", "inicio": "2026-04-01"}, headers=H("o"), timeout=30).status_code in (403, 404)


# Plano de contas: GET reflete, PDF contábil usa, vazio volta ao padrão
def test_plano_contas():
    r = requests.put(U("/plano-contas"), json={"contas": {"desp_salarios": "  4.1.1 Ordenados  ", "fgts_recolher": "2.9 FGTS X", "nao_existe": "z", "inss_recolher": ""}}, headers=H(), timeout=30)
    assert r.json() == {"ok": True, "salvas": 2}
    g = {c["chave"]: c for c in requests.get(U("/plano-contas"), headers=H(), timeout=30).json()["contas"]}
    assert len(g) == 15 and g["desp_salarios"]["valor"] == "4.1.1 Ordenados" and g["inss_recolher"]["valor"] == ""
    t = txt(requests.get(U("/competencias/2026-01/pdf/contabil"), params=T(), timeout=30).content)
    assert "4.1.1 Ordenados" in t and "2.1.4.01 INSS a recolher" in t, t[:500]
    requests.put(U("/plano-contas"), json={"contas": {}}, headers=H(), timeout=30)
    csv = requests.get(U("/competencias/2026-01/pdf/contabil_csv"), params=T(), timeout=30).text
    assert "3.1.1.01 Salários e ordenados" in csv


# Recibo de envio: primeira abertura fixa, aberturas incrementa; documento mais recente por tipo
def test_recibo():
    oid, eid = S["c"]["oid"], S["eid"]
    base = {"office_id": oid, "empresa_id": eid, "competencia": "2026-02", "expira": dt.datetime(2099, 1, 1)}
    seed.db.folha_links.insert_many([
        {**base, "token": "TEST_r177a", "tipo": "resumo", "destino": "emp@example.com", "criado_em": dt.datetime(2026, 3, 1)},
        {**base, "token": "TEST_r177b", "tipo": "holerites", "destino": "bia@example.com", "destino_nome": "TEST_ Bia", "func_id": S["fid"], "criado_em": dt.datetime(2026, 3, 1)},
        {**base, "token": "TEST_r177x", "tipo": "resumo", "destino": "emp@example.com", "criado_em": dt.datetime(2026, 2, 1), "expira": dt.datetime(2020, 1, 1)}])
    assert requests.get(f"{BASE}/folha/doc/TEST_r177x", timeout=30).status_code == 404
    for _ in range(2):
        assert requests.get(f"{BASE}/folha/doc/TEST_r177a", timeout=30).content[:4] == b"%PDF"
    first = seed.db.folha_links.find_one({"token": "TEST_r177a"})["aberto_em"]
    d = {x["destino"]: x for x in requests.get(U("/competencias/2026-02/envio"), headers=H(), timeout=30).json()["destinos"]}
    assert set(d) == {"emp@example.com", "bia@example.com"}
    emp = d["emp@example.com"]["docs"]
    assert len(emp) == 1 and emp[0]["aberturas"] == 2 and emp[0]["aberto_em"], emp
    assert seed.db.folha_links.find_one({"token": "TEST_r177a"})["aberto_em"] == first
    bia = d["bia@example.com"]
    assert bia["nome"] == "TEST_ Bia" and bia["docs"][0]["aberto_em"] is None and bia["docs"][0]["aberturas"] == 0
    assert "token" not in str(d)


# Afastamentos: maternidade, acidente, validações, painel
def test_afast_maternidade():
    fid = _func("TEST_ Carla", 3000)
    S["fid_m"] = fid
    a = requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "maternidade", "inicio": "2026-06-01", "beneficio": "123"}, headers=H(), timeout=30)
    assert a.status_code == 200, a.text
    S["aid_m"] = a.json()["afast_id"]
    c = requests.get(U("/competencias/2026-06"), headers=H(), timeout=30).json()["calculo"]
    l = next(x for x in c["linhas"] if x["func_id"] == fid)
    assert l["sal_maternidade"] == 3000 and l["bruto"] == 3000, l
    assert c["totais"]["deducao_maternidade"] == 3000 and "Salário-maternidade" in (c["nota"] or "")
    # 120 dias: 01/06 a 28/09 -> setembro 28 dias de salário-maternidade, 2 trabalhados
    s = requests.get(U("/competencias/2026-09"), headers=H(), timeout=30).json()["calculo"]
    l9 = next(x for x in s["linhas"] if x["func_id"] == fid)
    assert l9["sal_maternidade"] == 2800, l9
    assert next(x for x in requests.get(U("/competencias/2026-10"), headers=H(), timeout=30).json()["calculo"]["linhas"] if x["func_id"] == fid)["sal_maternidade"] == 0


def test_afast_acidente_fgts():
    fid = _func("TEST_ Davi", 3000)
    a = requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "acidente", "inicio": "2026-06-01"}, headers=H(), timeout=30).json()
    S["aid_a"], S["fid_a"] = a["afast_id"], fid
    l = next(x for x in requests.get(U("/competencias/2026-06"), headers=H(), timeout=30).json()["calculo"]["linhas"] if x["func_id"] == fid)
    assert l["bruto"] == 1500 and l["fgts"] == 240, l  # FGTS sobre salário cheio
    l7 = next(x for x in requests.get(U("/competencias/2026-07"), headers=H(), timeout=30).json()["calculo"]["linhas"] if x["func_id"] == fid)
    assert l7["bruto"] == 0 and l7["fgts"] == 240, l7


def test_afast_insalubridade_afastado_mes_todo():
    # funcionário com insalubridade cadastrada e afastado o mês inteiro pelo INSS não deveria receber nada da empresa
    fid = _func("TEST_ Edu", 3000, insalubridade_pct=20)
    requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "incapacidade", "inicio": "2026-06-01"}, headers=H(), timeout=30)
    l = next(x for x in requests.get(U("/competencias/2026-08"), headers=H(), timeout=30).json()["calculo"]["linhas"] if x["func_id"] == fid)
    assert l["bruto"] == 0, f"afastado no mês inteiro recebe {l['bruto']} ({l['proventos']})"


def test_afast_validacoes():
    fid = S["fid_a"]
    assert requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "ferias", "inicio": "2026-06-01"}, headers=H(), timeout=30).status_code == 422
    assert requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "outro", "inicio": "2023-01-01"}, headers=H(), timeout=30).status_code == 400
    assert requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "outro", "inicio": "2026-06-10", "fim": "2026-06-01"}, headers=H(), timeout=30).status_code == 400
    assert requests.put(U(f"/funcionarios/{fid}/afastamentos/fa_nope"), params={"fim": "2026-07-01"}, headers=H(), timeout=30).status_code == 404
    assert requests.delete(U(f"/funcionarios/{fid}/afastamentos/fa_nope"), headers=H(), timeout=30).json()["ok"] is False


def test_afast_data_impossivel():
    # data que passa no regex mas não existe (31/02) não pode quebrar a competência
    fid = _func("TEST_ Fabi", 2000)
    r = requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "outro", "inicio": "2026-02-31"}, headers=H(), timeout=30)
    c = requests.get(U("/competencias/2026-06"), headers=H(), timeout=30)
    if r.status_code == 200:  # desfaz para não derrubar os próximos testes da mesma empresa
        requests.delete(U(f"/funcionarios/{fid}/afastamentos/{r.json()['afast_id']}"), headers=H(), timeout=30)
    assert r.status_code in (400, 422) and c.status_code == 200, (r.status_code, c.status_code)


def test_painel_afastados():
    hoje = dt.date.today().isoformat()
    fid = S["fid_a"]
    requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "incapacidade", "inicio": hoje, "beneficio": "999"}, headers=H(), timeout=30)
    p = requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30)
    assert p.status_code == 200, p.text
    af = [x for x in p.json()["afastados"] if x["func_id"] == fid]
    assert af and af[-1]["tipo_nome"].startswith("Auxílio") and af[-1]["razao"] == "TEST_ Rev177", af


def test_receita_pdf_ded():
    t = txt(requests.get(U("/competencias/2026-06/pdf/receita"), params=T(), timeout=30).content)
    assert "DED" in t and "maternidade" in t.lower(), t[:600]


def test_painel_maternidade_encerrada_nao_aparece():
    # salário-maternidade sem data de fim: o cálculo encerra em 120 dias, o painel também deveria
    fid = _func("TEST_ Gabi", 2500)
    ini = (dt.date.today() - dt.timedelta(days=200)).isoformat()
    a = requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "maternidade", "inicio": ini}, headers=H(), timeout=30).json()
    af = [x for x in requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30).json()["afastados"] if x["afast_id"] == a["afast_id"]]
    assert not af, f"maternidade iniciada há 200 dias ainda listada como afastada: {af}"


def test_afast_sobreposto():
    fid = S["fid_a"]
    r = requests.post(U(f"/funcionarios/{fid}/afastamentos"), json={"tipo": "incapacidade", "inicio": "2026-06-05"}, headers=H(), timeout=30)
    assert r.status_code in (400, 409), f"afastamento sobreposto aceito: {r.status_code}"
