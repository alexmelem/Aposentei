"""Carga das bases (Manual de Carga v1): contagens, escada, recusa, A_PREECHER fora de consulta, provisório marcado, sem inferência."""
import copy
import sys

import pytest

sys.path.insert(0, "/app/backend")
import bases as b  # noqa: E402
import leitura  # noqa: E402
import revisao  # noqa: E402
import empresa  # noqa: E402


def _base():
    c = b.carga()
    return copy.deepcopy(c["abas"]), copy.deepcopy(c["contabil"])


def test_contagens_da_aba_99_conferem():
    assert all(r["confere"] for r in b.verificacao())
    assert {r["item"]: r["encontrado"] for r in b.verificacao()}["documental"] == 106


def test_escada_decrescente_e_invertida_recusa():
    abas, ct = _base()
    assert b.validar(abas, ct) == []
    pl = abas["02_planos_taxas"]["linhas"]
    next(x for x in pl if x["nome"] == "Pacote de 240 créditos")["preco_por_credito_centavos"] = "500"
    assert "escada_de_preco_nao_decrescente" in b.validar(abas, ct)


def test_contagem_divergente_e_codigo_repetido_recusam():
    abas, ct = _base()
    abas["03_protocolo_cnis"]["linhas"].pop()
    assert "contagem:cnis" in b.validar(abas, ct)
    abas, ct = _base()
    abas["05_protocolo_pagamento"]["linhas"][1]["codigo"] = "PG-01"
    assert any(e.startswith("codigo_repetido:05_protocolo_pagamento") for e in b.validar(abas, ct))
    abas, ct = _base()
    abas["06_protocolo_exposicao"]["linhas"][0]["classe_risco"] = "outra"
    assert any(e.startswith("classe_risco_invalida") for e in b.validar(abas, ct))


def test_a_preencher_fora_de_consulta_e_provisorio_marcado():
    assert b.ativos("03_protocolo_cnis") == [] and len(b.pendentes("03_protocolo_cnis")) == 48
    assert b.ativos("08_dicionario_siglas") == [] and b.ativos("13_base_normativa_limites") == []
    ag = b.ativos("09_matriz_agentes")
    assert len(ag) == 23 and all(x["provisorio"] for x in ag)
    assert leitura.agente("ruído")["provisorio"] is True


def test_sem_inferencia_campo_vazio_continua_vazio():
    assert all(x.get("descricao") is None and x.get("rotulo_ancora") is None for x in b.pendentes("04_protocolo_ppp"))


def test_bases_alimentam_os_modulos():
    assert [r["rota"] for r in leitura.ROTAS] == [f"RP-0{i}" for i in range(1, 8)]
    assert len(revisao.CATALOGO) == 13 and [h["id"] for h in revisao.CATALOGO if not h["consumidor"]] == ["R13"]
    assert empresa.AVISO == b.texto("TX-03") and len(b.expressoes_proibidas()) == 7
    with pytest.raises(leitura.AgenteForaDaMatriz):
        leitura.agente("poeira de estrelas")
