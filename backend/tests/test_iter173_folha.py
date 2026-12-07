"""Iter173: Folha de pagamento do contador (empresas, funcionários, competência, status, importação, PDFs, férias/13º/rescisão, painel)."""
import io
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]
BASE = BASE.rstrip("/") + "/api"
COMP = "2026-11"
S = {}


def _office(kind: str):
    from server import make_jwt, hash_password
    uid = f"user_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    seed.db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST_ Folha {kind}", "provider": "email", "password_hash": hash_password("x123456"),
                              "perfil": kind, "created_at": now, "terms_accepted_at": now, "terms_version": __import__("server").TERMS_VERSION, "last_login_at": now})
    oid = f"of_TEST{uuid.uuid4().hex[:8]}"
    seed.db.offices.insert_one({"office_id": oid, "name": f"TEST_ Folha {kind}", "kind": kind, "owner_user_id": uid, "active": True, "created_at": now})
    seed.db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid}@example.com", "role": "proprietario", "status": "ativo", "created_at": now})
    seed.db.credit_grants.insert_one({"grant_id": f"gr_TEST_{oid}", "office_id": oid, "tipo": "compra", "prioridade": 2, "concedido": 20, "bonus": 0, "quantidade": 20,
                                      "valor_pago": 0.0, "origem": "TEST_", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    seed.db.subscriptions.insert_one({"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_contador", "periodicidade": "mensal",
                                      "pago_ate": now + __import__("datetime").timedelta(days=30), "folha": {"ativa": True, "desde": now}})
    tok = make_jwt(uid)
    return {"uid": uid, "oid": oid, "tok": tok, "h": {"Authorization": f"Bearer {tok}"}}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["c"] = _office("contabil")
    S["esc"] = _office("escritorio")
    yield
    for k in ("c", "esc"):
        o = S[k]
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.apagar(o["uid"], [o["oid"]])


def H():
    return S["c"]["h"]


# Catálogo
@pytest.mark.parametrize("perfil", ["contabil", "empresa", "escritorio", "consumidor"])
def test_catalogo(perfil):
    r = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30)
    assert r.status_code == 200, r.text
    if perfil in ("contabil", "empresa"):
        txt = r.text
        assert "folha-pagamento" in txt, perfil
        d = r.json()
        S.setdefault("cat", {})[perfil] = d


# Cálculo puro (INSS/IRRF 2026)
def test_inss_irrf_tabela():
    import folha
    assert folha.inss(3000) == 248.60
    assert folha.irrf(6000, folha.inss(6000), 0) == 385.10, folha.irrf(6000, folha.inss(6000), 0)
    assert folha.irrf(10000, folha.inss(10000), 0) == 1569.55, folha.irrf(10000, folha.inss(10000), 0)


# Empresas e permissão
def test_empresa_escritorio_403():
    r = requests.get(f"{BASE}/folha/empresas", headers=S["esc"]["h"], timeout=30)
    assert r.status_code == 403 and r.json()["detail"] == "folha_so_contador_empresa", r.text
    r = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ X"}, headers=S["esc"]["h"], timeout=30)
    assert r.status_code == 403, r.text


def test_empresa_criar_listar():
    r = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Padaria", "cnpj": "12.345.678/0001-90", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    S["eid"] = r.json()["empresa_id"]
    r = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ X", "regime": "lucro"}, headers=H(), timeout=30)
    assert r.status_code == 422, r.text
    r = requests.get(f"{BASE}/folha/empresas", headers=H(), timeout=30)
    assert any(e["empresa_id"] == S["eid"] and e["regime"] == "geral" for e in r.json()["empresas"]), r.text


def test_funcionario_crud():
    eid = S["eid"]
    body = {"nome": "TEST_ Ana", "cpf": "52998224725", "cargo": "Caixa", "admissao": "2024-03-10", "salario": 2900, "dependentes": 1, "vt": True}
    r = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json=body, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    S["fid"] = r.json()["func_id"]
    r = requests.put(f"{BASE}/folha/empresas/{eid}/funcionarios/{S['fid']}", json={**body, "salario": 3000}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    r = requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios", headers=H(), timeout=30)
    f = [x for x in r.json()["funcionarios"] if x["func_id"] == S["fid"]][0]
    assert f["salario"] == 3000 and f["dependentes"] == 1 and f["vt"] is True
    r = requests.put(f"{BASE}/folha/empresas/{eid}/funcionarios/ff_nope", json=body, headers=H(), timeout=30)
    assert r.status_code == 404


def test_competencia_calculo():
    eid, fid = S["eid"], S["fid"]
    r = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/{COMP}", headers=H(), timeout=30)
    assert r.status_code == 200 and r.json()["status"] == "aberta", r.text
    r = requests.put(f"{BASE}/folha/empresas/{eid}/competencias/{COMP}", json={"lancamentos": {fid: {"he50": 10, "faltas_dias": 1}}}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    r = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/{COMP}", headers=H(), timeout=30)
    c = r.json()["calculo"]
    l, t = c["linhas"][0], c["totais"]
    assert (l["bruto"], l["inss"], l["irrf"], l["fgts"], l["liquido"]) == (3145.45, 266.05, 0, 251.64, 2699.40), l
    assert (t["inss_patronal"], t["dctfweb"]) == (874.44, 1140.49), t
    assert c["vencimentos"] == {"salarios": "2026-12-05", "inss_irrf_dctfweb": "2026-12-18", "fgts_digital": "2026-12-18"}, c["vencimentos"]


def test_competencia_invalida():
    r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-13", headers=H(), timeout=30)
    assert r.status_code == 400, r.text


def test_pdfs():
    for tipo in ("holerites", "resumo", "guias"):
        r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/{COMP}/pdf/{tipo}", params={"token": S["c"]["tok"]}, timeout=30)
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF", (tipo, r.status_code, r.text[:200])
    r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/{COMP}/pdf/xyz", params={"token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 404


def test_status_fluxo():
    eid, url = S["eid"], f"{BASE}/folha/empresas/{S['eid']}/competencias/{COMP}"
    assert requests.post(f"{url}/status", params={"status": "conferida"}, headers=H(), timeout=30).status_code == 200
    r = requests.post(f"{url}/status", params={"status": "fechada"}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    cons = list(seed.db.consumos.find({"office_id": S["c"]["oid"], "key": f"folha:{eid}:{COMP}"}, {"_id": 0}))
    assert cons == [], cons  # adicional mensal da folha (R$ 100): fechar não conta uso do plano
    c = seed.db.folha_competencias.find_one({"office_id": S["c"]["oid"], "empresa_id": eid, "competencia": COMP})
    assert c["resultado"]["totais"]["bruto"] == 3145.45
    r = requests.put(url, json={"lancamentos": {}}, headers=H(), timeout=30)
    assert r.status_code == 409 and r.json()["detail"] == "competencia_fechada", r.text
    assert requests.post(f"{url}/status", params={"status": "guias_pagas"}, headers=H(), timeout=30).status_code == 200
    assert requests.post(f"{url}/status", params={"status": "xx"}, headers=H(), timeout=30).status_code == 422
    assert requests.post(f"{url}/status", params={"status": "aberta"}, headers=H(), timeout=30).status_code == 200
    c = seed.db.folha_competencias.find_one({"office_id": S["c"]["oid"], "empresa_id": eid, "competencia": COMP})
    assert c["status"] == "aberta" and c.get("resultado") is None
    # fechar de novo não cobra 2x
    requests.post(f"{url}/status", params={"status": "fechada"}, headers=H(), timeout=30)
    assert seed.db.consumos.count_documents({"office_id": S["c"]["oid"], "key": f"folha:{eid}:{COMP}"}) == 0  # fechar de novo também não cobra
    requests.post(f"{url}/status", params={"status": "aberta"}, headers=H(), timeout=30)


def test_importar_csv():
    eid = S["eid"]
    csv = ("nome;cpf;cargo;admissao;salario;dependentes;vt;he50;faltas\n"
           "TEST_ Ana;529.982.247-25;Caixa;10/03/2024;3.500,00;1;sim;5;0\n"
           "TEST_ Bruno;11144477735;Padeiro;01/02/2025;2.800,00;0;nao;0;2\n"
           "TEST_ SemSal;22233344405;X;01/02/2025;;0;nao;0;0\n"
           "TEST_ SemAdm;33344455506;X;;2000;0;nao;0;0\n")
    r = requests.post(f"{BASE}/folha/empresas/{eid}/importar", data={"competencia": "2026-10"}, files={"file": ("f.csv", csv.encode(), "text/csv")}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["criados"] == 1 and d["atualizados"] == 1 and len(d["erros"]) == 2 and d["linhas"] == 4, d
    fs = requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios", headers=H(), timeout=30).json()["funcionarios"]
    ana = [f for f in fs if f["func_id"] == S["fid"]][0]
    assert ana["salario"] == 3500, ana
    S["fid_b"] = [f for f in fs if f["nome"] == "TEST_ Bruno"][0]["func_id"]
    c = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-10", headers=H(), timeout=30).json()
    assert c["lancamentos"][S["fid"]]["he50"] == 5 and c["lancamentos"][S["fid_b"]]["faltas_dias"] == 2, c["lancamentos"]
    # volta salário para 3000 (rescisão abaixo)
    requests.put(f"{BASE}/folha/empresas/{eid}/funcionarios/{S['fid']}", json={"nome": "TEST_ Ana", "cpf": "52998224725", "admissao": "2024-03-10", "salario": 3000, "dependentes": 1, "vt": True}, headers=H(), timeout=30)


def test_importar_csv_virgula_xlsx_invalido():
    eid = S["eid"]
    csv = "nome,cpf,admissao,salario,he50\nTEST_ Carla,44455566607,2025-05-01,2500,3\n"
    r = requests.post(f"{BASE}/folha/empresas/{eid}/importar", data={"competencia": "2026-09"}, files={"file": ("f.csv", csv.encode(), "text/csv")}, headers=H(), timeout=30)
    assert r.status_code == 200 and r.json()["criados"] == 1, r.text
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Nome", "CPF", "Admissao", "Salario", "HE50"]); ws.append(["TEST_ Carla", "44455566607", "01/05/2025", "2.600,00", 4])
    buf = io.BytesIO(); wb.save(buf)
    r = requests.post(f"{BASE}/folha/empresas/{eid}/importar", data={"competencia": "2026-09"}, files={"file": ("f.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=H(), timeout=30)
    assert r.status_code == 200 and r.json()["atualizados"] == 1, r.text
    r = requests.post(f"{BASE}/folha/empresas/{eid}/importar", data={"competencia": "2026-09"}, files={"file": ("f.xlsx", b"PK\x03\x04lixo", "application/octet-stream")}, headers=H(), timeout=30)
    assert r.status_code == 422, r.text


def test_ferias():
    u = f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['fid']}/ferias"
    r = requests.get(u, params={"inicio": "2026-12-01", "dias": 30, "abono": "true"}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["gozo"] == 20 and d["aviso_ate"] == "2026-11-01" and d["pagar_ate"] == "2026-11-29", d
    assert d["proventos"][0][1] == 2000.0 and abs(d["proventos"][2][1] - 1333.33) < 0.01, d
    r = requests.get(u, params={"inicio": "2026-12-01", "dias": 30, "abono": "true", "pdf": "true", "token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"


def test_decimo():
    u = f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['fid']}/decimo"
    d1 = requests.get(u, params={"ano": 2026, "parcela": 1}, headers=H(), timeout=30).json()
    assert d1["avos"] == 12 and d1["liquido"] == 1500.0, d1
    d2 = requests.get(u, params={"ano": 2026, "parcela": 2}, headers=H(), timeout=30).json()
    assert d2["prazo"] == "2026-12-20" and d2["liquido"] < 1500, d2
    assert requests.get(u, params={"ano": 2026, "parcela": 3}, headers=H(), timeout=30).status_code == 422


def test_rescisao():
    u = f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['fid']}/rescisao"
    p = {"data": "2026-12-15", "motivo": "sem_justa_causa", "aviso_indenizado": "true", "saldo_fgts": 5000}
    d = requests.get(u, params=p, headers=H(), timeout=30).json()
    nomes = [x[0] for x in d["proventos"]]
    assert "Saldo de salário (15 dias)" in nomes and "Aviso prévio indenizado (36 dias)" in nomes, nomes
    assert "13º proporcional 2026 (12/12)" in nomes and "13º proporcional 2027 (1/12)" in nomes, nomes
    assert any(n.startswith("Férias proporcionais") for n in nomes), nomes
    fgts_mes = (100 * 15 + 100 * 36 + 3000 + 250) * .08  # FGTS do mês inclui o 13º da rescisão
    assert d["multa_fgts"] == round(.4 * (5000 + fgts_mes), 2) and d["prazo_pagamento"] == "2026-12-25", d
    S["resc"] = d
    r = requests.get(u, params={**p, "data": "2024-01-01"}, headers=H(), timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "data_antes_admissao", r.text
    r = requests.get(u, params={**p, "pdf": "true", "token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    f = seed.db.folha_funcionarios.find_one({"func_id": S["fid"]})
    assert f["demissao"] == "2026-12-15" and f["motivo_saida"] == "sem_justa_causa"


def test_painel():
    r = requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["competencias"]) == 6 and d["competencias"][0] == "2026-12", d["competencias"]
    e = [x for x in d["empresas"] if x["empresa_id"] == S["eid"]][0]
    st = {m["competencia"]: m["status"] for m in e["meses"]}
    assert st["2026-11"] == "aberta" and st["2026-12"] == "nao_iniciada", st
    assert d["vencimentos"]["competencia"] == "2026-11" and d["vencimentos"]["salarios"] == "2026-12-05"
    assert e["funcionarios"] == 2, e  # Ana demitida, Bruno + Carla ativos
    assert requests.get(f"{BASE}/folha/painel", headers=S["esc"]["h"], timeout=30).status_code == 403


# Bordas (validação de entrada)
def test_lancamento_texto_nao_500():
    eid = S["eid"]
    r = requests.put(f"{BASE}/folha/empresas/{eid}/competencias/2026-08", json={"lancamentos": {S["fid_b"]: {"he50": "abc"}}}, headers=H(), timeout=30)
    assert r.status_code in (200, 400, 422), (r.status_code, r.text[:200])
    r2 = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-08", headers=H(), timeout=30)
    assert r2.status_code == 200, (r2.status_code, r2.text[:200])


def test_ferias_abono_dias_curtos():
    r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['fid_b']}/ferias", params={"inicio": "2026-12-01", "dias": 5, "abono": "true"}, headers=H(), timeout=30)
    assert r.status_code in (400, 422) or r.json()["gozo"] > 0, r.text


def test_status_pula_fechada_sem_cobranca():
    """aberta -> guias_pagas direto: sem consumo e sem resultado congelado (regra de negócio a confirmar)."""
    url = f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-07"
    requests.get(url, headers=H(), timeout=30)
    r = requests.post(f"{url}/status", params={"status": "guias_pagas"}, headers=H(), timeout=30)
    assert r.status_code in (400, 409), (r.status_code, r.text)
