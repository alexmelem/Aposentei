"""Iter196: reforma tributária e dividendos no enquadramento, IR 2026 na isenção, exigências na restituição acima do teto,
PPP digital e vínculos fora do CNIS no planejamento, /api/conheca retirada (redireciona para o app web)."""
from datetime import date

import enquadramento  # noqa: F401  (registra o motor)
import motores as m

H = date(2026, 12, 8)


def test_enquadramento_reforma_e_dividendos():
    d = {"atividade": "servico_iii", "regime_atual": "simples", "receita_12m": "900000", "folha_12m": "200000", "clientes": "empresas", "lucros_mes": "80000",
         "linhas": [{"numero": "1", "descricao": "consultoria", "valor": "50000", "aliquota": "3"}]}
    r = enquadramento.enquadramento(d, H)
    tit = [b["titulo"] for b in r["blocos"]]
    assert "Reforma tributária: o que muda para esta empresa" in tit and "Lucros e dividendos aos sócios" in tit
    ref = next(b for b in r["blocos"] if b["titulo"].startswith("Reforma"))
    assert any("regime de caixa" in i["rotulo"].lower() for i in ref["itens"])
    div = next(b for b in r["blocos"] if b["titulo"].startswith("Lucros"))
    assert "R$ 8.000,00" in div["itens"][1]["valor"]
    assert all("(" in p["texto"] for p in r["roteiro"]), "cada passo cita a norma"


def test_enquadramento_sem_dividendos_e_presumido():
    r = enquadramento.enquadramento({"atividade": "servico_iii", "regime_atual": "presumido", "receita_12m": "900000", "folha_12m": "200000"}, H)
    assert not any(b["titulo"].startswith("Lucros") for b in r["blocos"])
    assert any("CBS e IBS" in p["texto"] for p in r["roteiro"])


def test_isencao_ir_lei_15270():
    r = m.isencao_ir({"doenca": list(m.DOENCAS)[0], "data_laudo": "01/01/2024", "linhas": [{"ano": "2026", "ir_retido": "3000", "rendimento": "50000"}]}, H)
    assert any("Lei 15.270/2025" in a["texto"] for a in r["achados"])


def test_restituicao_teto_exigencias():
    e = m.esquema("restituicao_teto")
    assert [c["id"] for c in e["campos"]] == ["situacao_receita", "prazo_exigencia"]
    r = m.restituicao_teto({"situacao_receita": "intimacao", "prazo_exigencia": "12/12/2026",
                            "linhas": [{"competencia": "01/2026", "vinculo": "A", "remuneracao": "8000", "descontado": "900"},
                                       {"competencia": "01/2026", "vinculo": "B", "remuneracao": "5000", "descontado": "500"}]}, H)
    assert r["achados"][0]["nivel"] == "erro"
    assert any(b["titulo"] == "Exigências da Receita e retificações" for b in r["blocos"])
    assert any("retifique a DIRPF" in p["texto"] for p in r["roteiro"])


def test_planejamento_ppp_digital_e_vinculo_fora_cnis():
    e = m.esquema("planejamento")
    assert "ppp" in e["como_obter"] and any("CNIS" in t for t in e["como_obter"]["ctps"])
    b = {"nascimento": "10/03/1975", "sexo": "m", "tempo_anos": "25", "media_atual": "5000", "objetivo": "maior", "forma": "autonomo",
         "linhas": [{"empresa": "X", "inicio": "01/01/2000", "fim": "01/01/2003", "funcao": "vendedor", "especial": "nao", "no_cnis": "nao"}]}
    r = m.planejamento(b, H)
    assert "não aparece no CNIS" in r["achados"][0]["texto"]
