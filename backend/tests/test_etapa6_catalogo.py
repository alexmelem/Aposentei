"""Etapa 6: catálogo, planos e taxas (Prompt 6 regravado, CSV como fonte de verdade)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/app/backend")
import catalogo as cat  # noqa: E402
import cobranca as cob  # noqa: E402

I = cat.carregar()


# dez/2026: contagem atual 13/20/8 e contábil 22 carregados (18 habilitados, 3 restritos, 1 bloqueado = peça judicial)
def test_contagem_atual_e_contabil_18_3_1():
    assert {k: len(v) for k, v in I.items()} == {"consumidor": 13, "escritorio": 20, "empresa": 8, "contabil": 22}
    niveis = [x["nivel"] for x in I["contabil"]]
    assert (niveis.count("habilitado"), niveis.count("restrito"), niveis.count("bloqueado")) == (18, 3, 1)
    assert [x["slug"] for x in I["contabil"] if x["nivel"] == "bloqueado"] == ["peca-judicial-recurso"]
    assert not any(x["provisorio"] for x in I["contabil"]) and cat.validar(I) == []
    assert I["contabil"][0]["slug"] == "folha-pagamento" and I["contabil"][0]["nome"] == cat.NOMES_CLAROS["folha-pagamento"]
    assert len(cat.prateleira(I, "contabil")) == 21


def test_itens_fieis_ao_csv():
    v = {x["slug"]: x for x in I["consumidor"]}
    assert v["revisao-beneficio"]["nome"] == cat.NOMES_CLAROS["revisao-beneficio"] and v["revisao-beneficio"]["ordem"] == 4
    p = {x["slug"]: x for x in I["escritorio"]}
    assert v["pagamento-nao-recebido"]["ordem"] == 5 and v["relatorio-caso"]["preco_centavos"] == p["leitura-cnis"]["creditos"] * cat.PRECO_CREDITO_CENT
    assert p["analise-revisao"]["creditos"] == 12 and p["analise-revisao"]["creditos_reaproveitamento"] == 3
    assert p["diagnostico-caso"]["nome"] == cat.NOMES_PRO["diagnostico-caso"] and p["diagnostico-caso"]["nome"].startswith("Triagem do caso — ")
    assert {"conferencia-pagamento", "requerimento-pagamento"} <= set(p)


def test_escada_valida_e_invertida_reprovada():
    assert cob.validar_escada() == []
    orig = dict(cob.PLANOS["multi"])
    try:
        cob.PLANOS["multi"]["mensal"] = cob.PLANOS["pro"]["mensal"] / cob.PLANOS["pro"]["creditos"] * cob.PLANOS["multi"]["creditos"] * 1.5  # acima do Pro por crédito
        assert "escada_nao_decrescente" in cob.validar_escada()
    finally:
        cob.PLANOS["multi"].update(orig)


def test_pacote_abaixo_do_plano_reprovado_e_taxa_igual_ao_plano_aceita():
    orig = dict(cob.PACOTES)
    try:
        entrada = min(cob.PLANOS.values(), key=lambda x: x["creditos"])
        cob.PACOTES[240] = round(entrada["mensal"] / entrada["creditos"] * 240 * 0.5, 2)  # metade do preço por crédito do plano de entrada
        assert "pacote_abaixo_do_plano_de_entrada" in cob.validar_escada()
    finally:
        cob.PACOTES.clear(); cob.PACOTES.update(orig)
    ot = cob.TAXAS["marca_propria"]
    try:
        teto = min(cob.PLANOS.values(), key=lambda x: x["creditos"])["mensal"]
        cob.TAXAS["marca_propria"] = ("Marca própria", teto)
        assert "taxa_acima_do_plano_mais_barato" not in cob.validar_escada()
        cob.TAXAS["marca_propria"] = ("Marca própria", teto + 1)
        assert "taxa_acima_do_plano_mais_barato" in cob.validar_escada()
    finally:
        cob.TAXAS["marca_propria"] = ot


def test_nome_de_beneficio_reprovado(tmp_path: Path):
    f = tmp_path / "c.csv"
    # dez/2026: o título vem de NOMES_CLAROS (o CSV não manda mais no nome); validar() hoje só checa contagem e travessão
    src = cat.CSV.read_text(encoding="utf-8")
    f.write_text(src, encoding="utf-8")
    it = cat.carregar(f)
    assert cat.validar(it) == []
    assert not any(n in cat._ascii(x["nome"]).split(" — ")[0] for p in cat.CONTAGEM for x in it[p] for n in ("aposentadoria por idade", "pensao por morte", "loas"))
    it["consumidor"][0]["nome"] = "Sem travessao"
    assert "nome_sem_travessao:" + it["consumidor"][0]["slug"] in cat.validar(it)


def test_consumidor_sem_credito_escritorio_sem_preco_e_categoria_separada():
    assert all("creditos" not in x for x in cat.vitrine(I))
    assert all(not any(k.startswith("preco") for k in x) for x in cat.prateleira(I))
    comum = {x["slug"] for x in cat.prateleira(I, "empresa")} & {x["slug"] for x in cat.prateleira(I)}
    assert comum <= {"mapa-auto-infracao", "planejamento-empresario"}, comum  # dez/2026: serviços compartilhados


def test_primeira_faixa_sem_preco_nem_numero():
    f1 = cat.faixas_planos(cob.PLANOS)[0]
    assert not any(ch.isdigit() for ch in str(f1)) or set(f1) == {"faixa", "categoria", "titulo"}
    assert not any(ch.isdigit() for ch in f1["titulo"] + f1["categoria"])


def test_contabil_bloqueado_recusado_e_regra_condicional():
    bloq = next(x["slug"] for x in I["contabil"] if x["nivel"] == "bloqueado")
    with pytest.raises(PermissionError):
        cat.consumir_credito(I, "contabil", bloq)
    base = next(x["creditos"] for x in I["empresa"] if x["slug"] == "auditoria-exposicao")
    assert cat.consumir_credito(I, "empresa", "auditoria-exposicao", funcoes=51) == base + 1
    assert cat.consumir_credito(I, "empresa", "auditoria-exposicao", funcoes=50) == base
    assert cat.consumir_credito(I, "escritorio", "correcao-vinculos", reaproveita=True) == 1
