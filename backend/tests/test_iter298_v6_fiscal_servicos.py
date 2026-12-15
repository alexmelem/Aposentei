"""Iter298 (Especificação v6, frentes 1, 2 e 5): grupos numerados do catálogo, numeração contínua dos serviços, novos serviços da empresa,
crédito fiscal por custo (usos), e regressão de NFS-e (PL-01 sem assinatura, FISCAL-01 com orçamento esgotado). Não chama a ACBr de produção."""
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

NOVOS = ("tese-defensiva-auto", "conferencia-retencao", "simulacao-desoneracao", "conferencia-compensacao", "mapa-tecnico-tempo-especial")
GRUPOS_EMPRESA = [("I", "Exposição e risco"), ("II", "Auto de infração e defesa"), ("III", "Folha e contribuição"), ("IV", "Crédito e planejamento"), ("V", "Funções do espaço")]
ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
CNPJ = "11222333000181"


def _novo(kind, plano=None):
    uid, tok = seed.criar_usuario(f"TEST_ Iter298 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter298 {kind}", "kind": kind}, headers=h, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    for p, b in (("/me/private-ack", {}), ("/me/perfil-inicial", {"perfil": kind}), ("/me/consentimento-ia", {"aceito": True})):
        requests.post(f"{API}{p}", json=b, headers=h, timeout=30)
    if plano:
        now = dt.datetime.now(dt.timezone.utc)
        seed.db.subscriptions.insert_one({"office_id": oid, "status": "ativa", "ilimitado": True, "plano": plano, "periodicidade": "mensal", "pago_ate": now + dt.timedelta(days=30), "user_id": uid})
    return {"uid": uid, "oid": oid, "h": {**h, "X-Office-Id": oid}}


@pytest.fixture(scope="module")
def contas():
    c = {"empresa": _novo("empresa", "ilim_empresa"), "contabil": _novo("contabil"), "escritorio": _novo("escritorio"), "empresa_sem": _novo("empresa")}
    yield c
    for x in c.values():
        for col in ("franquia_mes", "nfse_emitentes", "nfse_notas", "nfse_log", "acbr_downloads", "credit_usos_extra"):
            seed.db[col].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])


def _servicos(c):
    r = requests.get(f"{API}/espaco/servicos", headers=c["h"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["servicos"]


# Frente 1/5: grupos I..V e numeração contínua (empresa)
class TestServicosEmpresa:
    def test_grupos_e_numeracao(self, contas):
        sv = _servicos(contas["empresa"])
        nums = [x["numero"] for x in sv]
        assert nums == [f"{i:02d}" for i in range(1, len(sv) + 1)], nums
        vistos = list(dict.fromkeys((x["grupo_ordem"], x["grupo"]) for x in sv))
        print(vistos)
        assert vistos[:5] == GRUPOS_EMPRESA, vistos
        ordens = [x["grupo_ordem"] for x in sv]
        assert ordens == sorted(ordens, key=ROMANOS.index), "grupos fora de ordem"

    def test_novos_servicos_proprios(self, contas):
        sv = {x["slug"]: x for x in _servicos(contas["empresa"])}
        for s in NOVOS:
            assert s in sv, f"{s} ausente"
            assert not sv[s].get("outro_perfil"), sv[s]
            assert sv[s]["grupo_ordem"] in ("I", "II", "III", "IV"), sv[s]

    def test_pagina_novos_servicos(self, contas):
        for s in NOVOS:
            r = requests.get(f"{API}/espaco/servico/{s}", headers=contas["empresa"]["h"], timeout=30)
            assert r.status_code == 200, f"{s}: {r.status_code} {r.text[:200]}"


# Frente 5: numeração contínua também para contábil e escritório
@pytest.mark.parametrize("kind", ["contabil", "escritorio"])
def test_numeracao_continua_outros(contas, kind):
    sv = _servicos(contas[kind])
    assert [x["numero"] for x in sv] == [f"{i:02d}" for i in range(1, len(sv) + 1)]
    ordens = [x["grupo_ordem"] for x in sv]
    assert ordens == sorted(ordens, key=ROMANOS.index), list(dict.fromkeys(zip(ordens, [x["grupo"] for x in sv])))
    # cada grupo tem um único numeral
    m = {}
    for x in sv:
        m.setdefault(x["grupo"], set()).add(x["grupo_ordem"])
    assert all(len(v) == 1 for v in m.values()), m


# Frente 1: catálogo público com grupos
def test_catalogo_grupos_empresa():
    r = requests.get(f"{API}/catalogo", params={"perfil": "empresa"}, timeout=30)
    assert r.status_code == 200
    gs = r.json()["grupos"]
    print(gs)
    assert [(g["ordem"], g["nome"]) for g in gs][:5] == GRUPOS_EMPRESA
    assert all(isinstance(g["total"], int) and g["total"] > 0 for g in gs)
    itens = r.json()["itens"]
    assert sum(g["total"] for g in gs) == len(itens)


# Frente 2: resumo fiscal por usos
class TestFiscal:
    def test_usos_com_plano(self, contas):
        r = requests.get(f"{API}/office/fiscal", headers=contas["empresa"]["h"], timeout=30)
        assert r.status_code == 200, r.text
        u = r.json()["usos"]
        assert u["por_credito"] == 20
        assert u["plano"] == 59.34 and u["usados"] == 0 and u["restam"] == 59.34, u
        assert u["custos"]["Integra: declarar"] == 1.67 and u["custos"]["Integra: apoiar e monitorar"] == 0

    def test_sem_plano(self, contas):
        r = requests.get(f"{API}/office/fiscal", headers=contas["empresa_sem"]["h"], timeout=30)
        assert r.status_code == 200 and r.json()["itens"] is None


# Regressão NFS-e: PL-01 sem assinatura; FISCAL-01 com orçamento esgotado e sem pacote (bloqueia antes de chamar a ACBr)
class TestNfseRegressao:
    NOTA = {"cnpj": CNPJ, "tomador_doc": "52998224725", "tomador_nome": "TEST_ Tomador", "valor": 10.0, "descricao": "TEST_ servico", "codigo_servico": "010101", "confirmar": True}

    def _emitente(self, c):
        seed.db.nfse_emitentes.insert_one({"office_id": c["oid"], "cnpj": CNPJ, "nome_razao_social": "TEST_ Emit", "certificado_ok": True, "removido_em": None,
                                           "proximo_numero": 1, "codigo_municipio": "3550308", "uf": "SP", "regime": "simples"})

    def test_pl01_sem_assinatura(self, contas):
        c = contas["empresa_sem"]
        self._emitente(c)
        r = requests.post(f"{API}/office/nfse/notas", json=self.NOTA, headers=c["h"], timeout=60)
        print(r.status_code, r.text[:300])
        assert r.status_code == 402 and r.json()["detail"]["codigo"] == "PL-01"

    def test_fiscal01_orcamento_esgotado(self, contas):
        c = contas["empresa"]
        self._emitente(c)
        mes = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m")
        seed.db.franquia_mes.update_one({"office_id": c["oid"], "mes": mes}, {"$set": {"uc": 10_000_000, "notas": 999}}, upsert=True)
        f = requests.get(f"{API}/office/fiscal", headers=c["h"], timeout=30).json()
        assert f["usos"]["restam"] == 0 and f["pacote"] == 0, f  # garantia: não chega na ACBr
        r = requests.post(f"{API}/office/nfse/notas", json=self.NOTA, headers=c["h"], timeout=60)
        print(r.status_code, r.text[:300])
        assert r.status_code == 402 and r.json()["detail"]["codigo"] == "FISCAL-01"
        assert seed.db.nfse_notas.count_documents({"office_id": c["oid"]}) == 0
