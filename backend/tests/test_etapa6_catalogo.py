"""Etapa 6: catálogo, planos e taxas (Prompt 6 regravado, CSV como fonte de verdade)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/app/backend")
import catalogo as cat  # noqa: E402
import cobranca as cob  # noqa: E402

I = cat.carregar()


def test_contagem_fecha_9_15_6_e_contabil_8_3_6_provisorio():
    assert {k: len(v) for k, v in I.items()} == {"consumidor": 9, "escritorio": 15, "empresa": 6, "contabil": 17}
    niveis = [x["nivel"] for x in I["contabil"]]
    assert (niveis.count("habilitado"), niveis.count("restrito"), niveis.count("bloqueado")) == (8, 3, 6)
    assert not any(x["provisorio"] for x in I["contabil"]) and cat.validar(I) == []  # catálogo contábil v2 (FECHADO)
    assert I["contabil"][0]["nome"] == "Conferência de evento e folha" and I["contabil"][0]["creditos"] == 2


def test_itens_fieis_ao_csv():
    v = {x["slug"]: x for x in I["consumidor"]}
    assert v["revisao-beneficio"]["nome"] == "Análise guiada de revisão do benefício" and v["revisao-beneficio"]["ordem"] == 4
    assert v["pagamento-nao-recebido"]["ordem"] == 5 and v["relatorio-caso"]["preco_centavos"] == 9700
    p = {x["slug"]: x for x in I["escritorio"]}
    assert p["analise-revisao"]["creditos"] == 5 and p["analise-revisao"]["creditos_reaproveitamento"] == 3
    assert {"conferencia-pagamento", "requerimento-pagamento"} <= set(p)


def test_escada_valida_e_invertida_reprovada():
    assert cob.validar_escada() == []
    orig = dict(cob.PLANOS["multi"])
    try:
        cob.PLANOS["multi"]["mensal"] = 1400.0  # 7,00 por crédito: acima do Pro
        assert "escada_nao_decrescente" in cob.validar_escada()
    finally:
        cob.PLANOS["multi"].update(orig)


def test_pacote_abaixo_do_plano_reprovado_e_taxa_igual_ao_plano_aceita():
    orig = dict(cob.PACOTES)
    try:
        cob.PACOTES[240] = 1000.0  # 4,17 por crédito
        assert "pacote_abaixo_do_plano_de_entrada" in cob.validar_escada()
    finally:
        cob.PACOTES.clear(); cob.PACOTES.update(orig)
    ot = cob.TAXAS["marca_propria"]
    try:
        cob.TAXAS["marca_propria"] = ("Marca própria", 349.0)
        assert "taxa_acima_do_plano_mais_barato" not in cob.validar_escada()
        cob.TAXAS["marca_propria"] = ("Marca própria", 350.0)
        assert "taxa_acima_do_plano_mais_barato" in cob.validar_escada()
    finally:
        cob.TAXAS["marca_propria"] = ot


def test_nome_de_beneficio_reprovado(tmp_path: Path):
    f = tmp_path / "c.csv"
    src = cat.CSV.read_text(encoding="utf-8").replace("Simulação do meu benefício", "Aposentadoria por idade")
    f.write_text(src, encoding="utf-8")
    assert "nome_de_beneficio:simulacao-beneficio" in cat.validar(cat.carregar(f))


def test_consumidor_sem_credito_escritorio_sem_preco_e_categoria_separada():
    assert all("creditos" not in x for x in cat.vitrine(I))
    assert all(not any(k.startswith("preco") for k in x) for x in cat.prateleira(I))
    assert {x["slug"] for x in cat.prateleira(I, "empresa")}.isdisjoint({x["slug"] for x in cat.prateleira(I)})


def test_primeira_faixa_sem_preco_nem_numero():
    f1 = cat.faixas_planos(cob.PLANOS)[0]
    assert not any(ch.isdigit() for ch in str(f1)) or set(f1) == {"faixa", "categoria", "titulo"}
    assert not any(ch.isdigit() for ch in f1["titulo"] + f1["categoria"])


def test_contabil_bloqueado_recusado_e_regra_condicional():
    bloq = next(x["slug"] for x in I["contabil"] if x["nivel"] == "bloqueado")
    with pytest.raises(PermissionError):
        cat.consumir_credito(I, "contabil", bloq)
    assert cat.consumir_credito(I, "empresa", "auditoria-exposicao", funcoes=51) == 4
    assert cat.consumir_credito(I, "empresa", "auditoria-exposicao", funcoes=50) == 3
    assert cat.consumir_credito(I, "escritorio", "correcao-vinculos", reaproveita=True) == 1
