"""Iter149: conferência técnica do PPP (_ppp_conferir -> IA extrai -> CAEPI -> ppp_analise.analisar).
PPP sintético em PDF (reportlab): ruído 88 dB(A) cruzando 18/11/2003, EPI eficaz S com CA 5745 (protetor auditivo válido),
químico com CA inexistente, GFIP 00, responsável dos registros começando depois do início, sem representante legal;
2º período com CA 10174 (respirador vencido em 2004) declarado para ruído e GFIP 04. IA real. Rode com -n 0."""
import asyncio
import io
import json
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402
import ppp_analise  # noqa: E402

LINHAS = [
    "PERFIL PROFISSIOGRAFICO PREVIDENCIARIO - PPP",
    "SECAO I - DADOS ADMINISTRATIVOS",
    "1 CNPJ: 11.111.111/0001-11   2 Nome Empresarial: TEST METALURGICA ALFA LTDA   3 CNAE: 2511-0/00",
    "4 Nome do Trabalhador: TEST JOAO DA SILVA   6 NIT: 123.45678.90-1   7 Data Nascimento: 10/05/1965   8 Sexo: M",
    "13 LOTACAO E ATRIBUICAO",
    "13.1 Periodo: 01/01/2001 a 31/12/2005  13.2 CNPJ: 11.111.111/0001-11  13.3 Setor: Estamparia  13.4 Cargo: Operador de Prensa",
    "13.5 Funcao: Operador de Prensa  13.6 CBO: 7243-15  13.7 Codigo Ocorrencia GFIP: 00",
    "13.1 Periodo: 01/01/2006 a 31/12/2008  13.2 CNPJ: 11.111.111/0001-11  13.3 Setor: Caldeiraria  13.4 Cargo: Caldeireiro",
    "13.5 Funcao: Caldeireiro  13.6 CBO: 7244-10  13.7 Codigo Ocorrencia GFIP: 04",
    "14 PROFISSIOGRAFIA",
    "14.1 Periodo: 01/01/2001 a 31/12/2005  14.2 Descricao das Atividades: Opera prensas excentricas de 80 toneladas durante toda a",
    "jornada, alimentando chapas de aco, retirando pecas estampadas, limpando o ferramental com solvente (tolueno) e lubrificando.",
    "14.1 Periodo: 01/01/2006 a 31/12/2008  14.2 Descricao das Atividades: Corta, dobra e solda chapas de aco carbono em caldeiraria,",
    "com uso continuo de esmerilhadeira e martelete pneumatico durante toda a jornada de trabalho, de modo habitual e permanente.",
    "SECAO II - REGISTROS AMBIENTAIS",
    "15 EXPOSICAO A FATORES DE RISCOS",
    "15.1 Periodo  15.2 Tipo  15.3 Fator de Risco  15.4 Itens/Intensidade  15.5 Tecnica Utilizada  15.6 EPC Eficaz  15.7 EPI Eficaz  15.8 CA EPI",
    "01/01/2001 a 31/12/2005   F   Ruido continuo   88 dB(A)   NHO-01 Fundacentro (dosimetria)   N   S   CA 5745",
    "01/01/2001 a 31/12/2005   Q   Tolueno (solvente)   qualitativo   avaliacao qualitativa   N   S   CA 987654",
    "01/01/2006 a 31/12/2008   F   Ruido continuo   92 dB(A)   NHO-01 Fundacentro (dosimetria)   N   S   CA 10174",
    "16 RESPONSAVEL PELOS REGISTROS AMBIENTAIS",
    "16.1 Periodo: 01/06/2002 a (atual)  16.2 NIT: 987.65432.10-0  16.3 Registro Conselho de Classe: CREA-SP 5060123456",
    "16.4 Nome do Profissional Legalmente Habilitado: TEST CARLOS ENGENHEIRO DE SEGURANCA",
    "SECAO IV - RESPONSAVEIS PELAS INFORMACOES",
    "Declaramos, para todos os fins de direito, que as informacoes prestadas neste documento sao verdadeiras.",
    "20 Data Emissao PPP: 15/03/2010   21 REPRESENTANTE LEGAL: (em branco)   NIT: (em branco)   Carimbo e assinatura: (sem assinatura)",
]


def ppp_pdf() -> bytes:
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 810
    for ln in LINHAS:
        c.setFont("Helvetica", 7)
        c.drawString(20, y, ln)
        y -= 12
    c.save()
    return b.getvalue()


@pytest.fixture(scope="module")
def conf():
    texto = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(ppp_pdf())).pages)
    assert "88 dB(A)" in texto
    r = asyncio.run(server._ppp_conferir([f"--- Arquivo: ppp_test.pdf ---\n{texto}"]))
    assert r, "_ppp_conferir devolveu None (extração falhou)"
    print("DADOS", json.dumps(r["dados"], ensure_ascii=False)[:3000])
    print("TEXTO\n" + ppp_analise.texto(r))
    return r


def _itens(conf, idx):
    return [x["texto"] for x in conf["periodos"][idx]["itens"]]


def _todos(conf):
    return " | ".join(x["texto"] for p in conf["periodos"] for x in p["itens"])


def test_dois_periodos(conf):
    assert len(conf["periodos"]) == 2, [p["periodo"] for p in conf["periodos"]]


def test_ruido_cruza_2003(conf):
    t = " | ".join(_itens(conf, 0))
    assert "dentro do limite de 90 dB(A) de 01/01/2001 a 18/11/2003" in t, t
    assert "acima do limite de 85 dB(A) de 19/11/2003 a 31/12/2005" in t, t


def test_ca_5745_valido_e_inexistente(conf):
    t = " | ".join(_itens(conf, 0))
    assert "CA 5745 (PROTETOR AUDITIVO) válido" in t, t
    assert "CA 987654 não foi encontrado" in t, t


def test_ca_errado_e_vencido_segundo_periodo(conf):
    t = " | ".join(_itens(conf, 1))
    assert "CA 10174" in t and "venceu em 13/08/2004, antes do início" in t, t
    assert "não protege contra" in t, t
    assert "Código GFIP 04" in t, t


def test_gfip_00_incoerente(conf):
    t = " | ".join(_itens(conf, 0))
    assert "Código GFIP 00 (sem exposição)" in t and "incoerência" in t, t


def test_responsavel_so_depois(conf):
    t = " | ".join(_itens(conf, 0))
    assert "só começa depois do início" in t, t
    assert "só começa depois" not in " | ".join(_itens(conf, 1))


def test_representante_ausente(conf):
    assert any("representante legal" in g for g in conf["gerais"]), conf["gerais"]
    assert not any("sem registro em conselho" in g for g in conf["gerais"]), conf["gerais"]


def test_precedentes_e_curadoria(conf):
    ids = {p["id"] for p in conf["precedentes"]}
    for need in ("STF-555", "TNU-174", "TNU-208", "TNU-88", "CRPS-12", "STJ-694"):
        assert need in ids, ids
    txt = ppp_analise.texto(conf)
    for linha in txt.splitlines():
        if linha.startswith("• TNU, Tema 88") or linha.startswith("• CRPS, Enunciado 12"):
            assert "A CONFERIR PELA CURADORIA" in linha, linha
        if linha.startswith("• STF, Tema 555") or linha.startswith("• TNU, Tema 174") or linha.startswith("• TNU, Tema 208"):
            assert "A CONFERIR" not in linha, linha
