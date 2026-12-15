import pytest
import core.crm as CRM
import core.custos as C
import core.djen as D
import core.motores.lacunas as L
import core.portal as PT
import core.precos as P
import core.servicos as S
import core.suporte as SUP
def test_precos_validos():
    assert P.valida() == []
def test_servicos_validos():
    assert S.valida() == []
def test_crm_valido():
    assert CRM.valida() == []
def test_lacunas_validas():
    assert L.valida() == []
def test_credito_deriva_de_usa_ia():
    for s in S.CATALOGO:
        assert s.creditos == (1 if s.usa_ia else 0), s.slug
def test_sem_slug_duplicado():
    slugs = [s.slug for s in S.CATALOGO]
    assert len(slugs) == len(set(slugs))
def test_cada_perfil_tem_entrada_e_destaque():
    for perfil in S.PERFIS:
        assert S.da_etapa(perfil, 1), perfil
        assert 1 <= len(S.destaques(perfil)) <= 3, perfil
def test_nf_e_consulta_em_todos_profissionais():
    for perfil in ("escritorio", "contabil", "empresa"):
        S.pode(perfil, "emissao-nfse")
        S.pode(perfil, "consulta-receita")
def test_contabil_nao_executa_peca_judicial():
    with pytest.raises(PermissionError):
        S.pode("contabil", "peca-judicial-recurso")
def test_autonomia_por_perfil_e_plano():
    for perfil in P.PERFIS:
        for p in P.degraus(perfil):
            assert p.custo_pct <= 40, perfil + "/" + p.codigo
            assert p.margem_pct >= 55, perfil + "/" + p.codigo
def test_preco_igual_entre_perfis():
    for c in ("basico", "inter", "pro"):
        assert P.plano("escritorio", c).mensal == P.plano("contabil", c).mensal
def test_teto_nunca_passa_do_degrau_seguinte():
    casos = [("contabil", {"notas": 60, "declaracoes": 8}),
             ("contabil", {"notas": 500, "declaracoes": 50}),
             ("escritorio", {"leituras": 200})]
    for perfil, consumo in casos:
        r = P.cobranca(perfil, consumo)
        ordem = P.degraus(perfil)
        atual = next(p for p in ordem if p.codigo == r["plano"])
        i = ordem.index(atual)
        if i + 1 < len(ordem):
            assert r["cobranca"] < ordem[i + 1].mensal
def test_contador_grande_cai_no_volume():
    r = P.cobranca("contabil", {"notas": 500, "declaracoes": 50})
    assert r["plano"] == "volume"
def test_excedente_cobre_custo():
    assert P.EXCEDENTE["nota"] > P.CUSTO["nota"]
    assert P.EXCEDENTE["declaracao"] > P.CUSTO["declaracao"]
def test_fixo_conta_so_confirmado():
    assert C.fixo_total() == sum(c.valor for c in C.FIXOS if c.confirmado)
    assert "hostinger" in C.fixo_pendente()
def test_djen_sanitiza_html_hostil():
    t = D.sanitizar('<div class="fixed inset-0 z-50" style="x">Oi <script>alert(1)</script></div>')
    assert "class" not in t and "style" not in t and "script" not in t and "Oi" in t
def test_djen_variantes_de_oab():
    v = D.Oab("123456", "PA").variantes()
    assert v[0] == "123456" and "-O" in v[1]
def test_djen_limite_por_plano():
    assert D.pode_monitorar("basico", 0)["permitido"] is True
    assert D.pode_monitorar("basico", 1)["permitido"] is False
def test_portal_token_isolado():
    t = PT.emitir("c1", "o1")
    assert PT.abrir(t) == ("c1", "o1")
    with pytest.raises(PermissionError):
        PT.abrir("invalido")
def test_suporte_escala_assunto_de_caso():
    assert SUP.precisa_escalar("qual o prazo do meu recurso?") is True
    assert SUP.precisa_escalar("como emito nota fiscal?") is False
def test_suporte_respeita_teto():
    s = SUP.Sessao("u1", mensagens=SUP.TETO_MENSAGENS_DIA)
    ok, motivo = s.permite()
    assert ok is False and motivo == "limite_dia"
def test_conversao_especial():
    assert L.converter_especial(25, "H")["fator"] == 1.40
    assert L.converter_especial(10, "H")["aplicavel"] is False
