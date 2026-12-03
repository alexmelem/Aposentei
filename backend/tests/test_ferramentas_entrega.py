"""Leitura automática (parse e teto), PDF da entrega e carga de feriados locais. Sem chamada externa."""
import sys
from datetime import date

sys.path.insert(0, "/app/backend")
import entrega_pdf as pdf  # noqa: E402
from normas import Calendario  # noqa: E402
from scripts import carga_feriados as cf  # noqa: E402


def test_pdf_gera_com_aviso_e_rodape():
    b = pdf.gerar("Escritório X", "Leitura do CNIS", "Aviso antes do conteúdo", pdf.blocos_de("leitura_cnis", {"total": 2, "estados": {"CN-01": "ok", "CN-02": None}}),
                  {"versao": 1, "base": "base-12", "hash": "abc", "data": "03/12/2026"})
    assert b[:4] == b"%PDF" and len(b) > 1500


def test_blocos_guia_sem_tabela_e_nao_sei():
    bl = pdf.blocos_de("guia_empresa", {"itens": [{"pergunta": "P1?", "resposta": "nao_sei"}, {"pergunta": "P2?", "resposta": "Sim"}]})
    assert bl == [("P1?", ["Não sei (não encontrado)"]), ("P2?", ["Sim"])]


def test_blocos_prova_declara_que_nao_encerra():
    bl = pdf.blocos_de("prova_substituta", {"periodos": [{"inicio": "2000-01-01", "fim": "2001-01-01", "rotas": [{"rota": "RP-01", "nome": "Laudo", "limite": "L"}]}]})
    assert "não encerra" in bl[-1][1][0]


def test_estaduais_27_ufs_com_fonte():
    est = cf.estaduais()
    assert {f["uf"] for f in est} >= set(cf.UFS) - {"MT", "MG"}  # MT e MG não têm feriado próprio além do nacional
    assert all(f["fonte"] and f["escopo"] == "estadual" for f in est)
    assert any(f["uf"] == "SP" and f["data"] == "2026-07-09" for f in est)


def test_municipais_capitais_corpus_christi_movel():
    mun = cf.municipais()
    assert len({f["municipio"] for f in mun}) == 25  # 27 capitais menos Brasília (sem município) e Campo Grande (sem feriado fixo)
    assert any(f["municipio"] == "São Paulo" and f["data"] == "2026-06-04" for f in mun)  # Corpus Christi 2026
    assert all(f["fonte"] for f in mun)


def test_calendario_respeita_uf_e_municipio():
    cal = Calendario(cf.estaduais() + cf.municipais(), [], None)
    assert cal.dia(date(2026, 7, 9), "SP")["tipo"] == "feriado"
    assert cal.dia(date(2026, 7, 9), "RJ")["tipo"] == "util"
    assert cal.dia(date(2026, 1, 25), "SP", "São Paulo")["escopo"] == "municipal"
    assert cal.dia(date(2026, 1, 26), "SP", "Campinas")["tipo"] == "util"
