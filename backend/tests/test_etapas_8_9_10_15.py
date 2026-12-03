"""Etapas 8 (RQ-053 a RQ-056), 9 (RQ-057 a RQ-060, RQ-097 a RQ-100), 10 (RQ-061 a RQ-064) e 15 (RQ-081 a RQ-088)."""
import sys
from datetime import date

import pytest

sys.path.insert(0, "/app/backend")
import captura as cap  # noqa: E402
import catalogo as cat  # noqa: E402
import empresa as emp  # noqa: E402
import leitura as lt  # noqa: E402


# ---------------------------------------------------------------- Etapa 8
def test_hibrido_registra_leitura_por_pagina():
    r = cap.avaliar([{"texto_nativo": True}, {"dpi": 150, "nitidez": "0.8", "contraste": "0.6", "confianca_bruta": "0.95"}], 1)
    assert r["arquivo"] == "hibrido" and [p["natureza"] for p in r["paginas"]] == ["nativo", "imagem"]
    assert r["paginas"][1]["qualidade"]["baixa"] and r["paginas"][1]["qualidade"]["motivos"] == ["dpi"]


def test_camada_invisivel_nao_eleva_confianca():
    assert cap.confianca({"camada_ocr": True, "confianca_bruta": "0.99"}) == cap.confianca({"confianca_bruta": "0.99"}) == "0.85"


def test_nenhum_formato_recusado_e_trava_por_credito():
    r = cap.avaliar([{"camada_ocr": True}] * 45, 2)
    assert r["creditos_necessarios"] == 3 and r["paginas_liberadas"] == 40 and r["travado"]


def test_devolucao_bloqueada_sem_copia_salvo_termo_de_excecao():
    tudo = {g: True for g in cap.PORTOES}
    assert cap.devolucao(tudo)["liberada"]
    sem = {**tudo, "copia_conferida": False}
    assert not cap.devolucao(sem)["liberada"]
    assert cap.devolucao(sem, "O cliente precisa do original hoje para audiência marcada.")["liberada"]
    assert not cap.devolucao({**sem, "folhas_conferidas": False}, "O cliente precisa do original hoje para audiência marcada.")["liberada"]


# ---------------------------------------------------------------- Etapa 9
def test_cobertura_fecha_48_sem_nulo_e_sem_ancora_nao_verificavel():
    r = lt.leitura("CNIS", {"CN-02": {"ancora": "Vínculos", "estado": "ok"}, "CN-03": {"estado": "ok"}})
    assert r["total"] == 48 and not r["nulos"]
    assert r["estados"]["CN-03"] == "nao_verificavel"  # posição/valor sem âncora não conta


def test_impedimento_de_documento_para_no_documento():
    r = lt.leitura("CNIS", {"CN-01": {"ancora": "Identificação", "estado": "impedido"}})
    assert set(r["estados"].values()) == {"impedido_documento"}


def test_gate_de_dado_sensivel():
    hoje = date(2026, 12, 3)
    assert not lt.gate_sensivel({}, hoje)
    assert not lt.gate_sensivel({"aceite": True, "finalidade": "analise", "revogado_em": "2026-11-01"}, hoje)
    assert not lt.gate_sensivel({"aceite": True, "finalidade": "analise", "valido_ate": "2026-12-01"}, hoje)
    assert lt.gate_sensivel({"aceite": True, "finalidade": "analise"}, hoje)


def test_caso_sem_ppp_termina_com_mapa_de_prova_entregue():
    m = lt.mapa_prova([{"inicio": "1990-01-01", "fim": "1995-04-28", "tem_ppp": False}, {"inicio": "2000-01-01", "fim": "2005-01-01", "tem_ppp": True}])
    rotas = m["periodos"][0]["rotas"]
    assert m["entregue"] and not m["encerrado_por_falta_de_ppp"] and [r["rota"] for r in rotas] == [f"RP-0{i}" for i in range(1, 8)]
    assert all(r["limite"] and r["garantida"] is False for r in rotas)


# ---------------------------------------------------------------- Etapa 10
def test_agente_inexistente_e_erro_declarado_nunca_lista_vazia():
    with pytest.raises(lt.AgenteForaDaMatriz):
        lt.agente("agente_que_nao_existe")


def test_especificacao_exigida_para_hidrocarboneto_solvente_agrotoxico():
    for a in ("hidrocarboneto", "solvente", "agrotoxico"):
        assert lt.agente(a)["situacao"] == "falta_especificacao" and lt.agente(a, "tolueno")["situacao"] == "ok"
    assert lt.agente("ruido")["situacao"] == "ok"


def test_ppp_mudanca_de_funcao_descontinuidade_e_aplicabilidade():
    per = [{"inicio": "2010-01-01", "fim": "2012-12-31", "funcoes": ["soldador", "ajudante"], "agentes": [{"nome": "ruido"}]},
           {"inicio": "2013-03-01", "fim": "2015-01-01", "funcoes": ["soldador"], "agentes": []}]
    r = lt.analisar_ppp(per, "nativo", {})
    tipos = [a["tipo"] for a in r["achados"]]
    assert "mudanca_de_funcao_nao_separada" in tipos and "descontinuidade_interna" in tipos
    assert len(r["pontos"]) == 58 and sum(1 for v in r["pontos"].values() if v == "nao_aplicavel") == 10
    assert not set(lt.PPP_CAPTURA) & set(r["pedidos_ao_empregador"])
    assert sum(1 for v in lt.analisar_ppp(per, "imagem", {})["pontos"].values() if v == "nao_aplicavel") == 0


def test_assinatura_ilegivel_nao_e_ausente():
    assert lt.assinatura("ilegivel") == "ilegivel_presente" != lt.assinatura("ausente")


def test_matriz_cobre_exatamente_o_dicionario():
    for a in lt.MATRIZ:
        assert lt.agente(a, "x")["agente"] == a


# ---------------------------------------------------------------- Etapa 15
def test_auditoria_24_pontos_e_seis_blocos_com_nao_sei():
    assert emp.auditoria({})["total"] == 24
    telas = emp.guia_telas()
    assert {t["bloco"] for t in telas} == {1, 2, 3, 4, 5, 6} and all(emp.NAO_SEI in t["opcoes_extra"] for t in telas)


def test_documento_do_guia_com_aviso_antes_do_botao():
    d = emp.documento_guia({"B1-1": "Indústria"})
    assert d["entrega"]["ordem"].index("aviso") < d["entrega"]["ordem"].index("botao_download") and d["entrega"]["aviso"]
    assert d["itens"][1]["situacao"] == "nao_verificavel"


def test_sem_nome_de_trabalhador_nem_diagnostico():
    with pytest.raises(ValueError):
        emp.sanitizar({"nome_trabalhador": "Fulano"})
    with pytest.raises(ValueError):
        emp.sanitizar({"obs": "CPF 123.456.789-09"})


def test_teses_so_da_base_conflito_sem_resolucao_e_desfecho_sem_percentual():
    base = [{"id": "T1", "status": "vigente", "dispositivo": "art. X"}, {"id": "T2", "status": "quarentena", "dispositivo": "art. Y"}, {"id": "T3", "status": "vigente", "dispositivo": ""}]
    assert [t["id"] for t in emp.teses_citaveis(base)] == ["T1"]
    c = emp.conflitos(["T1", "T4"], [{"a": "T1", "b": "T4", "tipo": "prova_contraditoria"}])
    assert c[0]["resolucao"] is None and len(emp.TIPOS_CONFLITO) == 6
    assert emp.desfecho("acolhimento_parcial") == {"desfecho": "acolhimento_parcial"}
    assert emp.cobertura(["P1", "P2"], {"P1": "D1"})[1]["situacao"] == "sem_cobertura"


def test_empresa_recusa_servico_de_beneficio_do_trabalhador():
    i = cat.carregar()
    assert all(not emp.servico_de_beneficio(x["slug"]) for x in i["empresa"])
    assert emp.servico_de_beneficio("leitura-cnis-ppp") and emp.servico_de_beneficio("simulacao-aposentadoria")
