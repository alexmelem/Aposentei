"""Iter284: Visão Geral da empresa (GET /office/gestao/visao), atividade (servico/comercio/ambos) e cota ACBr do admin (consulta só leitura, sem emitir)."""
import datetime as dt
import os
import sys
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

HOJE = dt.date.today()


def _office(kind):
    uid, tok = seed.criar_usuario(f"TEST_ Iter284 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter284 {kind}", "kind": kind}, headers=h)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    return {"uid": uid, "h": h, "oid": oid}


@pytest.fixture(scope="module")
def offs():
    o = {k: _office(k) for k in ("empresa", "contabil")}
    yield o
    for x in o.values():
        seed.db.gestao_lanc.delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])


def _det(r):
    d = r.json().get("detail")
    return d.get("codigo") if isinstance(d, dict) else d


def _lanc(h, **kw):
    b = {"tipo": "receber", "descricao": "TEST_ L", "valor": 100, "vencimento": HOJE.isoformat(), **kw}
    r = requests.post(f"{API}/office/gestao/lancamentos", json=b, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["lanc_id"]


# ---- Visão Geral: perfis
def test_visao_vazia_empresa(offs):
    r = requests.get(f"{API}/office/gestao/visao", headers=offs["empresa"]["h"])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["saldo"] == 0 and j["variacao_pct"] is None and len(j["semanas"]) == 4 and j["ultimas"] == []
    assert j["a_receber"] == {"total": 0, "qtd": 0, "atrasados": 0} and j["atividade"] == "ambos"
    assert [s["rotulo"] for s in j["semanas"]] == ["Semana 1", "Semana 2", "Semana 3", "Semana 4"]


def test_visao_403_outros_perfis(offs):
    r = requests.get(f"{API}/office/gestao/visao", headers=offs["contabil"]["h"])
    assert r.status_code == 403 and _det(r) == "GE-01", r.text


def test_visao_sem_token():
    r = requests.get(f"{API}/office/gestao/visao")
    assert r.status_code == 401


# ---- Visão Geral: números
def test_visao_numeros(offs):
    h = offs["empresa"]["h"]
    rec_pago = _lanc(h, tipo="receber", valor=1000, descricao="TEST_ Venda paga")
    pag_pago = _lanc(h, tipo="pagar", valor=300, descricao="TEST_ Aluguel pago")
    _lanc(h, tipo="receber", valor=250.5, descricao="TEST_ Rec aberto")
    _lanc(h, tipo="pagar", valor=80, descricao="TEST_ Pag atrasado", vencimento=(HOJE - dt.timedelta(days=40)).isoformat())
    _lanc(h, tipo="receber", valor=50, descricao="TEST_ Pago na criacao", pago=True)
    for lid in (rec_pago, pag_pago):
        r = requests.patch(f"{API}/office/gestao/lancamentos/{lid}", json={"pago": True}, headers=h)
        assert r.status_code == 200, r.text
    j = requests.get(f"{API}/office/gestao/visao", headers=h).json()
    assert j["saldo"] == 750.0, j
    assert j["mov_mes"] == 750.0 and j["variacao_pct"] is None  # saldo inicial 0
    assert j["entradas_mes"] == 1050.0 and j["saidas_mes"] == 300.0
    semana = min((HOJE.day - 1) // 7, 3)
    assert j["semanas"][semana]["entradas"] == 1050.0 and j["semanas"][semana]["saidas"] == 300.0
    assert j["a_receber"] == {"total": 250.5, "qtd": 1, "atrasados": 0}
    assert j["a_pagar"] == {"total": 80.0, "qtd": 1, "atrasados": 1}
    assert len(j["ultimas"]) == 5 and all("_id" not in u for u in j["ultimas"])
    assert {u["descricao"] for u in j["ultimas"]} >= {"TEST_ Venda paga", "TEST_ Aluguel pago"}
    # desmarcar pago volta pro a receber
    requests.patch(f"{API}/office/gestao/lancamentos/{rec_pago}", json={"pago": False}, headers=h)
    j2 = requests.get(f"{API}/office/gestao/visao", headers=h).json()
    assert j2["saldo"] == -250.0 and j2["a_receber"]["qtd"] == 2
    # remover sai da visão
    requests.patch(f"{API}/office/gestao/lancamentos/{pag_pago}", json={"remover": True}, headers=h)
    j3 = requests.get(f"{API}/office/gestao/visao", headers=h).json()
    assert j3["saldo"] == 50.0


# ---- atividade
@pytest.mark.parametrize("ativ", ["servico", "comercio", "ambos"])
def test_atividade(offs, ativ):
    h = offs["empresa"]["h"]
    r = requests.put(f"{API}/office/gestao/atividade", json={"atividade": ativ}, headers=h)
    assert r.status_code == 200, r.text
    assert requests.get(f"{API}/office/gestao/visao", headers=h).json()["atividade"] == ativ


def test_atividade_invalida_e_outro_perfil(offs):
    r = requests.put(f"{API}/office/gestao/atividade", json={"atividade": "industria"}, headers=offs["empresa"]["h"])
    assert r.status_code == 422
    r = requests.put(f"{API}/office/gestao/atividade", json={"atividade": "servico"}, headers=offs["contabil"]["h"])
    assert r.status_code == 403 and _det(r) == "GE-01"


def test_visao_apoio_bloqueado(offs):
    o = offs["empresa"]
    seed.db.office_members.update_one({"office_id": o["oid"], "user_id": o["uid"]}, {"$set": {"role": "apoio"}})
    try:
        r = requests.get(f"{API}/office/gestao/visao", headers=o["h"])
        assert r.status_code == 403 and _det(r) == "apoio_sem_conteudo", r.text
    finally:
        seed.db.office_members.update_one({"office_id": o["oid"], "user_id": o["uid"]}, {"$set": {"role": "proprietario"}})


# ---- ACBr cota (admin)
@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
    if r.status_code != 200:
        pytest.skip(f"admin login falhou: {r.status_code} {r.text[:200]}")
    j = r.json()
    tok = j.get("token") or j.get("session_token") or j.get("access_token")
    return {"Authorization": f"Bearer {tok}"}


def test_acbr_cota_requer_admin(offs):
    assert requests.get(f"{API}/admin/acbr/cota").status_code == 401
    assert requests.get(f"{API}/admin/acbr/cota", headers=offs["empresa"]["h"]).status_code == 403
    assert requests.put(f"{API}/admin/acbr/cota", json={"limite": 1}, headers=offs["empresa"]["h"]).status_code == 403


def test_acbr_cota_get_e_put(admin_h):
    antes = seed.db.app_settings.find_one({"key": "acbr_cota"}, {"_id": 0}) or {}
    r = requests.get(f"{API}/admin/acbr/cota", headers=admin_h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j) >= {"creditos", "percentual", "limite", "baixo", "checado_br", "console", "compra_automatica"}
    assert j["creditos"] == 0 and j["baixo"] is True and j["compra_automatica"] is False and j["console"].startswith("https://")
    lim_orig = j["limite"]
    try:
        r = requests.put(f"{API}/admin/acbr/cota", json={"limite": 7}, headers=admin_h)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert requests.get(f"{API}/admin/acbr/cota", headers=admin_h).json()["limite"] == 7
        assert requests.put(f"{API}/admin/acbr/cota", json={"limite": -1}, headers=admin_h).status_code == 422
    finally:
        requests.put(f"{API}/admin/acbr/cota", json={"limite": lim_orig}, headers=admin_h)
        if antes.get("alertado_em"):  # PUT zera o alertado_em: devolve para não repetir o e-mail de aviso
            seed.db.app_settings.update_one({"key": "acbr_cota"}, {"$set": {"alertado_em": antes["alertado_em"], "alertado_creditos": antes.get("alertado_creditos")}})


# ---- regressão: /espaco/funcoes com marca própria (gravada como bool pelo cobranca.py) dava 500 (AttributeError 'bool'.get)
def test_espaco_funcoes_com_marca_propria(offs):
    o = offs["empresa"]
    seed.db.subscriptions.update_one({"office_id": o["oid"]}, {"$set": {"marca_propria": True}}, upsert=True)
    r = requests.get(f"{API}/espaco/funcoes", headers=o["h"])
    assert r.status_code == 200, r.text
    mp = [a for a in r.json()["plano"]["adicionais"] if a["chave"] == "marca_propria"]
    assert mp and mp[0]["ativo"] is True
