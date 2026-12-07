"""Iter181 (review): regressões da folha — leitura do eSocial (vrCpSeg, indApuracao=2, retificação, CSV) e datas impossíveis em férias/rescisão."""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


def _ev(cpf, cp=None, desc=None, apur=1):
    inner = (f"<vrCpSeg>{cp}</vrCpSeg>" if cp is not None else "") + (f"<vrDescSeg>{desc}</vrDescSeg>" if desc is not None else "")
    return (f"<evtBasesTrab Id='x'><ideEvento><indApuracao>{apur}</indApuracao></ideEvento><ideTrabalhador><cpfTrab>{cpf}</cpfTrab></ideTrabalhador>"
            f"<infoCpCalc>{inner}</infoCpCalc></evtBasesTrab>")


# eSocial: parser puro
def test_esocial_parser():
    from server import _esocial_inss
    x = f"<eSocial>{_ev('52998224725', cp='150.00', desc='100.00')}</eSocial>"
    assert _esocial_inss(x.encode()) == {"52998224725": 150.0}  # vrCpSeg prevalece
    assert _esocial_inss(f"<eSocial>{_ev('52998224725', desc='80.10')}</eSocial>".encode()) == {"52998224725": 80.1}  # fallback vrDescSeg
    both = f"<a>{_ev('52998224725', cp='99')}{_ev('52998224725', cp='300', apur=2)}</a>"
    assert _esocial_inss(both.encode()) == {"52998224725": 99.0}  # 13º ignorado
    ret = f"<a>{_ev('52998224725', cp='99')}{_ev('52998224725', cp='120')}</a>"
    assert _esocial_inss(ret.encode()) == {"52998224725": 120.0}  # retificação substitui
    csv = '"529.982.247-25";"1.234,56"\n"11144477735";"10,5"\n'
    assert _esocial_inss(csv.encode()) == {"52998224725": 1234.56, "11144477735": 10.5}
    csv2 = 'cpf,inss\n529.982.247-25,"81,08"\n'
    assert _esocial_inss(csv2.encode()) == {"52998224725": 81.08}


@pytest.fixture(scope="module")
def emp():
    o = _office("contabil")
    h = o["h"]
    eid = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Rev181", "regime": "geral", "rat_pct": 2}, headers=h, timeout=30).json()["empresa_id"]
    fid = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Rev181 F", "salario": 3000, "admissao": "2024-01-02"}, headers=h, timeout=30).json()["func_id"]
    yield {"h": h, "eid": eid, "fid": fid, "tok": o["tok"]}
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos"):
        seed.db[col].delete_many({"office_id": o["oid"]})
    seed.apagar(o["uid"], [o["oid"]])


# Datas impossíveis
@pytest.mark.parametrize("path,params", [("ferias", {"inicio": "2026-02-30", "dias": 10}), ("ferias", {"inicio": "2026-13-01", "dias": 10}),
                                         ("rescisao", {"data": "2026-04-31", "motivo": "sem_justa_causa"}), ("rescisao", {"data": "abc", "motivo": "sem_justa_causa"})])
def test_datas_impossiveis(emp, path, params):
    r = requests.get(f"{BASE}/folha/empresas/{emp['eid']}/funcionarios/{emp['fid']}/{path}", params=params, headers=emp["h"], timeout=30)
    ok = (400, 422) if params.get("data") == "abc" else (400,)  # formato errado cai na validação (422)
    assert r.status_code in ok, (path, params, r.status_code, r.text[:200])


# Férias emitidas entram no mês como provento e o líquido já pago sai como desconto
def test_ferias_no_mes(emp):
    r = requests.get(f"{BASE}/folha/empresas/{emp['eid']}/funcionarios/{emp['fid']}/ferias", params={"inicio": "2026-06-01", "dias": 30, "pdf": "true", "token": emp["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    c = requests.get(f"{BASE}/folha/empresas/{emp['eid']}/competencias/2026-06", headers=emp["h"], timeout=30).json()
    ln = [x for x in c["calculo"]["linhas"] if x["func_id"] == emp["fid"]][0]
    txt = str(ln)
    assert "Férias + 1/3 (30 dias, pagas no recibo)" in txt and "Férias já pagas no recibo (líquido)" in txt, txt[:600]
    assert abs(ln["bruto"] - 4000) < 0.05, ln["bruto"]  # 30 dias de férias: 3000 + 1/3
