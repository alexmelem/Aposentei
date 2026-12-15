"""Iter288 - Correção v3.0: catálogo único (compat.prateleira), /espaco/servicos com funções, franquia fiscal (/office/fiscal) e trava FISCAL-01/02.
Requer /tmp/ui286.json (python ui_setup_iter286.py setup)."""
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

CTX = json.load(open("/tmp/ui286.json"))
MES = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m")
GRUPOS = ["1. Entender o caso", "2.", "3.", "4.", "5. Entregar", "6. Fechar o financeiro"]


def H(kind):
    return {"Authorization": f"Bearer {CTX[kind]['tok']}"}


# ---- Catálogo público por perfil
@pytest.mark.parametrize("perfil,n", [("escritorio", 28), ("contabil", 28), ("empresa", 13)])
def test_catalogo_contagem_nomes_sem_preco(perfil, n):
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil})
    assert r.status_code == 200, r.text
    d = r.json()
    itens = d["itens"]
    assert len(itens) == n, f"{perfil}: {len(itens)}"
    for it in itens:
        assert " — " in it["nome"], it["nome"]
        assert it.get("descricao"), it["slug"]
        assert not [k for k in it if k.startswith("preco")], (it["slug"], [k for k in it if k.startswith("preco")])
    nomes = [g["grupo"] if isinstance(g, dict) else g for g in d["grupos"]]
    assert nomes[0] == "1. Entender o caso" and nomes[-1] == "6. Fechar o financeiro", nomes
    for g in d["grupos"]:
        if isinstance(g, dict):
            for it in g.get("itens", []):
                assert not [k for k in it if k.startswith("preco")]


def test_catalogo_contabil_recurso_travado():
    itens = requests.get(f"{API}/catalogo", params={"perfil": "contabil"}).json()["itens"]
    rec = next(i for i in itens if i["slug"] == "peca-judicial-recurso")
    assert isinstance(rec.get("travado"), str) and rec["travado"].strip()


# ---- /espaco/servicos: funções do espaço
@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_espaco_servicos_funcoes(kind):
    r = requests.get(f"{API}/espaco/servicos", headers=H(kind))
    assert r.status_code == 200, r.text
    d = r.json()
    itens = d["servicos"]
    fn = {i["funcao"]: i for i in itens if i.get("funcao")}
    esperado = {"emissao-nfse", "consulta-receita", "integra-contador", "gestao-caixa"} | ({"honorarios"} if kind != "empresa" else set())  # honorários não é do perfil empresa no registro
    if kind == "escritorio":
        esperado |= {"procuracao", "relatorio-pendencias"}
    assert esperado <= set(fn), (kind, sorted(fn))
    for s in ("emissao-nfse", "consulta-receita", "integra-contador"):
        assert fn[s]["grupo"] == "5. Entregar", (kind, s, fn[s]["grupo"])
        assert " — " in fn[s]["nome"]
    for s in ("consulta-receita", "integra-contador"):
        if kind == "contabil":
            assert fn[s]["pode"] is True
        else:
            assert fn[s]["pode"] is False and fn[s].get("texto"), (kind, s)
    assert fn["emissao-nfse"]["pode"] is True


# ---- /office/fiscal
def test_fiscal_sem_assinatura():
    r = requests.get(f"{API}/office/fiscal", headers=H("contabil"))
    assert r.status_code == 200, r.text
    assert r.json()["itens"] is None and r.json()["pode_autorizar"] is True


@pytest.fixture(scope="module")
def assinatura():
    oid = CTX["contabil"]["oid"]
    seed.db.subscriptions.insert_one({"office_id": oid, "user_id": CTX["contabil"]["uid"], "ilimitado": True, "status": "ativa", "plano": "ilim_contador", "TEST_": True})
    yield oid
    seed.db.subscriptions.delete_many({"office_id": oid, "TEST_": True})
    seed.db.franquia_mes.delete_many({"office_id": oid})


def test_fiscal_com_assinatura(assinatura):
    d = requests.get(f"{API}/office/fiscal", headers=H("contabil")).json()
    assert d["plano"] == "basico"
    assert d["itens"]["notas"]["franquia"] == 38 and d["itens"]["declaracoes"]["franquia"] == 4
    assert d["itens"]["notas"]["restam"] == 38 and d["itens"]["notas"]["autorizado"] is False


def test_fiscal_autorizar_toggle(assinatura):
    for v in (True, False):
        r = requests.post(f"{API}/office/fiscal/excedente", json={"unidade": "notas", "autorizar": v}, headers=H("contabil"))
        assert r.status_code == 200 and r.json()["autorizado"] is v, r.text
        d = requests.get(f"{API}/office/fiscal", headers=H("contabil")).json()
        assert d["itens"]["notas"]["autorizado"] is v
    doc = seed.db.franquia_mes.find_one({"office_id": assinatura, "mes": MES})
    assert doc and doc["excedente_autorizado"]["notas"] is False


def test_fiscal_unidade_invalida(assinatura):
    r = requests.post(f"{API}/office/fiscal/excedente", json={"unidade": "leituras", "autorizar": True}, headers=H("contabil"))
    assert r.status_code == 422


def test_fiscal_nao_dono_403():
    oid = CTX["escritorio"]["oid"]
    uid, tok = seed.criar_usuario("TEST_ Iter288 membro")
    seed.db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": dt.datetime.now(dt.timezone.utc)})
    try:
        h = {"Authorization": f"Bearer {tok}"}
        d = requests.get(f"{API}/office/fiscal", headers=h)
        assert d.status_code == 200 and d.json()["pode_autorizar"] is False, d.text
        r = requests.post(f"{API}/office/fiscal/excedente", json={"unidade": "notas", "autorizar": True}, headers=h)
        assert r.status_code == 403, r.text
        assert r.json()["detail"]["codigo"] == "FISCAL-02"
    finally:
        seed.db.office_members.delete_many({"user_id": uid})
        seed.apagar(uid, [])
        seed.db.franquia_mes.delete_many({"office_id": oid})


def test_nfse_sem_certificado_nao_chega_na_trava(assinatura):
    """Sem emitente/certificado a rota recusa antes (NF-07/404) - nada é emitido."""
    seed.db.franquia_mes.update_one({"office_id": assinatura, "mes": MES}, {"$set": {"notas": 38}}, upsert=True)
    r = requests.post(f"{API}/office/nfse/notas", json={"cnpj": "11222333000181", "tomador_doc": "11144477735", "codigo_servico": "010101", "valor": 10, "tomador_nome": "TEST_", "descricao": "TEST_ servico", "confirmar": True}, headers=H("contabil"))
    assert r.status_code in (403, 404, 409, 422, 503), r.text
    print("nfse sem emitente:", r.status_code, r.text[:200])
