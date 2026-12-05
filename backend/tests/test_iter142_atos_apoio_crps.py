"""Iter142: atos de apoio das teses (IN CRPS 1/2022, Resoluções CRPS 13/2025 e de 08/07/2026, IN RFB 2.110/2022) no recurso guiado.
Unit (base_curada) + G6 varrer + saúde da base + E2E (IA real) lendo os JSONs gerados por it142_e2e_gerar.py:
  python it142_e2e_gerar.py idade /tmp/it142_idade.json ; python it142_e2e_gerar.py maternidade /tmp/it142_maternidade.json
Limpeza: python it142_e2e_gerar.py cleanup /tmp/it142_<caso>.json. Rode com -n 0."""
import json, os, re, sys
import pytest
import requests
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_iter123_servicos_perfis import BASE
import base_curada as bc

B = bc.carregar()
OK, LAC = bc.teses_da_familia(B, "recurso_guiado")
POR = {t["codigo"]: t for t in OK}
CIT = bc.atos_citaveis(B)


# --- Unit: teses_da_familia / atos_apoio / bloco_teses
def test_par01_apoio_crps():
    apoio = {(a["tipo"], a["numero"]) for a in POR["PAR-01"]["apoio"]}
    assert ("Instrucao Normativa", "1/2022 (CRPS)") in apoio
    assert ("Resolucao", "13/2025 (CRPS)") in apoio
    assert any(a["data"] == "2026-07-08" for a in POR["PAR-01"]["apoio"])
    assert LAC == []


@pytest.mark.parametrize("cod", ["F-37", "F-38", "F-39", "F-40"])
def test_f37_40_apoio_in_crps(cod):
    assert [a["numero"] for a in POR[cod]["apoio"]] == ["1/2022 (CRPS)"]


@pytest.mark.parametrize("cod", ["CF-06", "CF-09"])
def test_cf_apoio_in_rfb(cod):
    assert [a["numero"] for a in POR[cod]["apoio"]] == ["2.110/2022 (RFB)"]


def test_pg_apoio_in_rfb():
    pg = [t for t in B["teses"] if str(t.get("codigo")).startswith("PG-0")]
    atos = {a["codigo"]: a for a in B["atos"]}
    assert pg and all("2.110/2022" in a["numero"] for t in pg for a in bc.atos_apoio(t, atos)), [(t["codigo"], t.get("atos_apoio")) for t in pg]


def test_bloco_teses_tem_apoio():
    s = bc.bloco_teses(OK)
    assert "apoio: Instrucao Normativa 1/2022 (CRPS) de 2022-12-28" in s
    assert "enunciado do CRPS só quando o benefício for o do enunciado" in s


# --- G6: formatos de citação da IN CRPS / Resolução CRPS não podem ser bloqueados como "ato fora da base"
@pytest.mark.parametrize("txt", [
    "Cito a Instrução Normativa CRPS nº 1/2022, de 28/12/2022.",
    "Cito a Instrução Normativa nº 1, de 28/12/2022, do CRPS.",
    "Cito a Instrução Normativa nº 1/2022, de 28/12/2022, do CRPS.",
    "Enunciado nº 19, aprovado pela Resolução nº 13/2025 do CRPS.",
    "Cito a Instrução Normativa nº 128/2022, de 28/03/2022.",
    "Cito a Instrução Normativa nº 2.110/2022, de 17/10/2022.",
])
def test_varrer_nao_bloqueia_atos_da_base(txt):
    assert bc.varrer(txt, CIT) == []


def test_varrer_bloqueia_ato_fora():
    assert bc.varrer("Cito a Instrução Normativa nº 77/2015.", CIT)


# --- Saúde da base
def test_saude_base():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login equipe falhou")
    s = requests.get(f"{BASE}/admin/base-curada/saude", headers={"Authorization": f"Bearer {r.json()['session_token']}"}, timeout=60)
    assert s.status_code == 200
    d = s.json()
    assert d["contagem"]["atos_citaveis"] >= 16
    blq = [x for x in d.get("divergencias") or [] if str(x.get("severidade")).upper() == "BLOQUEANTE" and "apoio" in json.dumps(x, ensure_ascii=False).lower()]
    assert blq == []


# --- E2E (IA real)
def _caso(c):
    arq = f"/tmp/it142_{c}.json"
    if not os.path.exists(arq):
        pytest.skip(f"rode it142_e2e_gerar.py {c} {arq}")
    d = json.load(open(arq))
    if not d.get("texto"):
        pytest.fail(f"peça não gerada: {d.get('erro')}")
    return d["texto"]


@pytest.mark.parametrize("c", ["idade", "maternidade"])
def test_e2e_cita_in_crps_e_lei(c):
    t = _caso(c)
    assert re.search(r"Instru[çc][ãa]o Normativa (CRPS )?n[ºo°]\s*1(/2022)?,? de 28/12/2022|Instru[çc][ãa]o Normativa CRPS n[ºo°]\s*1/2022", t), "IN CRPS 1/2022 não citada"
    assert "8.213" in t or "Portaria nº 125" in t


@pytest.mark.parametrize("c", ["idade", "maternidade"])
def test_e2e_sem_codigos_internos(c):
    t = _caso(c)
    assert not re.findall(r"\b(?:AT|CF|F|PAR|RV|PG)-\d+", t)
    assert "apoio:" not in t


def test_e2e_maternidade_enunciado19():
    assert re.search(r"Enunciado n?[ºo°]?\s*19", _caso("maternidade"))


def test_e2e_idade_sem_enunciado19():
    assert not re.search(r"Enunciado n?[ºo°]?\s*19|13/2025", _caso("idade"))
