# Iter361: CRM com as 11 etapas novas do funil "trabalho" (escritório/contábil/empresa), migração de etapas antigas, mover e etapa inválida.
# Requer: python /app/backend/tests/ui_setup_iter361_crm.py setup (e ... clean no fim)
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
NOVAS = ["prep_adm", "adm_feito", "aguardando", "exigencia", "pericia", "julg_adm", "prep_judicial", "judicial_andamento", "pericia_judicial", "julgamento", "recursos"]
MIGRA = {"protocolo": "adm_feito", "em_curso": "prep_adm", "recurso": "recursos", "acompanhamento": "aguardando"}


@pytest.fixture(scope="module")
def st():
    if not os.path.exists("/tmp/iter361.json"):
        pytest.skip("rode ui_setup_iter361_crm.py setup")
    return json.load(open("/tmp/iter361.json"))


def h(st, k):
    return {"Authorization": f"Bearer {st[k]['token']}"}


def funil(st, k):
    r = requests.get(f"{BASE}/office/crm/funil", headers=h(st, k), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_funil_trabalho_tem_11_etapas(st, kind):
    d = funil(st, kind)
    trab = next(f for f in d["funis"] if f["key"] == "trabalho")
    assert [e["key"] for e in trab["etapas"]] == NOVAS
    assert all(e["label"] for e in trab["etapas"])


def test_labels_escritorio(st):
    trab = next(f for f in funil(st, "escritorio")["funis"] if f["key"] == "trabalho")
    labels = [e["label"] for e in trab["etapas"]]
    assert labels == ["Preparando pedido administrativo", "Pedido administrativo feito", "Aguardando resultado", "Exigência", "Perícia",
                      "Julgamento administrativo", "Preparando ação judicial", "Ação judicial em andamento", "Perícia judicial", "Julgamento", "Recursos"]


def test_labels_contabil_adaptados(st):
    trab = next(f for f in funil(st, "contabil")["funis"] if f["key"] == "trabalho")
    labels = {e["key"]: e["label"] for e in trab["etapas"]}
    assert labels["adm_feito"] == "Pedido protocolado" and "CARF" in labels["julg_adm"]


@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_etapas_antigas_migram(st, kind):
    d = funil(st, kind)
    by = {c["client_id"]: c for c in d["clientes"]}
    for old, cid in st[kind]["legado"].items():
        assert by[cid]["etapa"] == MIGRA[old], (old, by[cid])
        assert by[cid]["funil"] == "trabalho"
    if kind == "escritorio":
        assert by[st[kind]["legado"]["protocolo"]]["etapa_nome"] == "Pedido administrativo feito"
    cnt = {e["key"]: e["count"] for e in d["etapas"]}
    assert cnt["adm_feito"] >= 1 and cnt["recursos"] >= 1


@pytest.mark.parametrize("etapa", ["exigencia", "pericia_judicial", "julgamento"])
def test_mover_etapa_nova(st, etapa):
    cid = st["escritorio"]["legado"]["protocolo"]
    r = requests.patch(f"{BASE}/office/crm/clientes/{cid}", headers=h(st, "escritorio"), json={"etapa": etapa}, timeout=30)
    assert r.status_code == 200, r.text
    c = requests.get(f"{BASE}/office/crm/clientes/{cid}", headers=h(st, "escritorio"), timeout=30)
    assert c.status_code == 200
    body = c.json()
    cli = body.get("cliente") or body
    assert cli["etapa"] == etapa


@pytest.mark.parametrize("etapa", ["protocolo", "em_curso", "xpto"])
def test_etapa_invalida_recusada(st, etapa):
    cid = st["escritorio"]["legado"]["em_curso"]
    r = requests.patch(f"{BASE}/office/crm/clientes/{cid}", headers=h(st, "escritorio"), json={"etapa": etapa}, timeout=30)
    assert r.status_code == 422 and "etapa_invalida" in r.text


def test_criar_cliente_etapa_nova_e_invalida(st):
    ok = requests.post(f"{BASE}/office/crm/clientes", headers=h(st, "contabil"), json={"name": "TEST_Novo Exig", "etapa": "exigencia", "whatsapp": "11999990000"}, timeout=30)
    assert ok.status_code == 200, ok.text
    bad = requests.post(f"{BASE}/office/crm/clientes", headers=h(st, "contabil"), json={"name": "TEST_Bad", "etapa": "protocolo", "whatsapp": "11999990000"}, timeout=30)
    assert bad.status_code == 422


def test_empresa_servico_nomes_proprios(st):
    """Empresa com atividade 'servico' tinha etapas próprias (Serviço em execução / Faturar NFS-e) mapeadas nas chaves antigas."""
    trab = next(f for f in funil(st, "empresa")["funis"] if f["key"] == "trabalho")
    labels = [e["label"] for e in trab["etapas"]]
    assert any("NFS-e" in l or "Serviço em execução" in l for l in labels), labels


def test_sem_plano_crm_402(st):
    r = requests.get(f"{BASE}/office/crm/funil", headers=h(st, "semcrm"), timeout=30)
    assert r.status_code == 402
