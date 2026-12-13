# Iter 263: relatório estilo novo (PDF), regras_analise com falta/média, LTCAT favorável/prejudicial,
# CNIS sem data de saída -> dia 1º do mês da última remuneração, docs já enviados não pedidos de novo.
import sys
from datetime import date

import pytest

sys.path.insert(0, "/app/backend")

import ficha_cliente as fc  # noqa: E402
import simulacao as sim  # noqa: E402
import conferencia as cf  # noqa: E402
import motores as mot  # noqa: E402
import relatorio_pdf as rp  # noqa: E402
import tempo_especial as te  # noqa: E402
import criterios as cr  # noqa: E402
import docs_enviados as de  # noqa: E402
import vinculos as vin  # noqa: E402

HOJE = date(2026, 12, 10)


# --- CNIS: vínculo sem saída termina no dia 1º do mês da última remuneração
class TestCnisSemFim:
    def test_ficha_fim_estimado(self):
        leit = {"vinculos": [{"empregador": "TEST_Empresa", "inicio": "01/03/2010", "fim": None,
                              "remuneracoes": [{"competencia": "04/2014", "valor": 2000}, {"competencia": "05/2014", "valor": 2100}]}]}
        a = fc.analisar(leit, HOJE)
        v = a["vinculos"][0]
        assert v["fim_estimado"] == "2014-05-01"
        txt = str(v.get("pendencias")) + str(v.get("acoes")) + str(a)
        assert "01/05/2014" in txt

    def test_simulacao_tempo_dos_vinculos(self):
        cnis = [{"empregador": "TEST_Emp", "inicio": "2010-03-01", "fim": None, "ultima": "2014-05-20"}]
        r = sim.tempo_dos_vinculos(cnis, [], [], HOJE, vin._d)
        d = r["vinculos_cnis"][0]
        assert d["fim_considerado"] == "2014-05-01"
        assert d["fonte_fim"] == "ultima_contribuicao"
        assert r["avisos_fim"] and r["avisos_fim"][0]["fim_considerado"] == "2014-05-01"

    def test_vin_ia_forca_dia_1(self):
        assert vin.fim_pela_ultima("2014-05-20") == date(2014, 5, 1)
        assert vin.fim_pela_ultima("20/05/2014") == date(2014, 5, 1)

    def test_conferencia_cf01_cf04(self):
        e = {"cnis": {"vinculos": [
            {"id": "v1", "empregador": "TEST_A", "inicio": "2000-01-01", "fim": "2005-12-31", "ancora": {"pagina": 1, "trecho": "A"}},
            {"id": "v2", "empregador": "TEST_B", "inicio": "2010-03-01", "fim": None, "ultima_competencia": "2014-05", "ancora": {"pagina": 1, "trecho": "B"}}]}}
        r1 = cf.cf01(e, {}, "base")
        s1 = str(r1)
        assert "TEST_B" in s1 and "01/05/2014" in s1, s1[:600]
        r4 = cf.cf04(e, {}, "base")
        assert "considerado até 01/05/2014" in str(r4)


# --- Motores: todas as regras analisadas, o que falta e a média usada
class TestRegrasAnalise:
    def test_regras_analise_estrutura(self):
        d = {"beneficio": "tempo", "nascimento": "10/04/1968", "sexo": "m", "media_atual": 3500, "tempo_anos": 31.4, "tempo_2019_anos": 24.5}
        r = mot.requerimento_beneficio(d, HOJE)
        ra = r.get("regras_analise")
        assert ra and len(ra) >= 3
        for x in ra:
            for k in ("regra", "cumpre", "quando", "itens", "falta", "media_texto", "valor", "percentual"):
                assert k in x, (k, x)
            assert isinstance(x["falta"], list)
        pts = [x for x in ra if any(i["rotulo"] == "Pontos (idade + tempo)" for i in x["itens"])]
        assert pts, [x["regra"] for x in ra]
        nao = [x for x in ra if not x["cumpre"]]
        assert nao and all(x["falta"] for x in nao if x["quando"] != "não cumpre nos próximos anos" or x["falta"])

    def test_direito_adquirido_media_80(self):
        d = {"beneficio": "tempo", "nascimento": "10/04/1958", "sexo": "m", "media_atual": 3500, "media_80": 4100, "tempo_anos": 38, "tempo_2019_anos": 35}
        r = mot.requerimento_beneficio(d, HOJE)
        tab = r.get("tabela") or {}
        assert "Média usada" in tab.get("colunas", [])
        s = str(tab.get("linhas"))
        assert "4.100" in s, s[:800]
        adq = [x for x in r["regras_analise"] if "4.100" in x["media_texto"]]
        assert adq

    def test_direito_adquirido_valor_respeita_teto(self):
        # média 80% acima do teto: valor na análise não pode passar do teto do INSS
        d = {"beneficio": "tempo", "nascimento": "10/04/1958", "sexo": "m", "media_atual": 3500, "media_80": 20000, "tempo_anos": 38, "tempo_2019_anos": 35}
        r = mot.requerimento_beneficio(d, HOJE)
        t = mot.teto((HOJE.year, HOJE.month))
        over = [(x["regra"], x["valor"]) for x in r["regras_analise"] if x["valor"] and t and x["valor"] > t + 0.01]
        assert not over, f"teto={t} regras acima do teto: {over}"


# --- PDF novo estilo
class TestPdf:
    def test_gerar_pdf_completo(self):
        d = {"beneficio": "tempo", "nascimento": "10/04/1968", "sexo": "m", "media_atual": 3500, "tempo_anos": 31.4, "tempo_2019_anos": 24.5}
        r = mot.requerimento_beneficio(d, HOJE)
        r["ltcat"] = te._ltcat({"enviado": True, "efeito": "Prejudicial", "motivo": "EPI eficaz", "pontos": [{"texto": "Ruído 80 dB", "favoravel": False}]})
        r["criterios"] = [{"id": "ltcat_efeito", "pergunta": "No conjunto?", "base_legal": "Lei", "resposta": "Sim", "favoravel": False, "detalhe": "x"}]
        r["documentos_enviados"] = ["CNIS (extrato do INSS)"]
        pdf = rp.gerar(r, logo_png=None, cliente="TEST_Cliente", doc_id="X1", emissao="10/12/2026", descricao="sub", cpf="52998224725", provas=True)
        assert pdf[:4] == b"%PDF" and len(pdf) > 3000

    def test_mascara_cpf(self):
        assert rp._mascara("529.982.247-25") == "***.982.247-**"
        assert rp._mascara("123") == ""


# --- LTCAT e critérios
class TestLtcat:
    @pytest.mark.parametrize("ent,esp", [("favorável ao segurado", "Favorável"), ("Prejudicial", "Prejudicial"), ("neutro", "Neutro"), ("xyz", "Neutro")])
    def test_efeito(self, ent, esp):
        assert te._ltcat({"enviado": True, "efeito": ent})["efeito"] == esp

    def test_desfavoravel_vira_prejudicial(self):
        assert te._ltcat({"enviado": True, "efeito": "Desfavorável"})["efeito"] == "Prejudicial"

    def test_sem_ltcat(self):
        l = te._ltcat(None)
        assert l["enviado"] is False and l["efeito"] == "Neutro" and "não foi enviado" in l["motivo"]
        l2 = te._ltcat({"enviado": False, "efeito": "Favorável"})
        assert l2["enviado"] is False and l2["efeito"] == "Neutro"

    def test_criterios_ltcat_sempre_no_tempo_especial(self):
        ids = [c[0] if isinstance(c, (list, tuple)) else c.get("id") for c in cr.lista(["cnis", "ppp"], "tempo_especial")]
        lt = [i for i in ids if str(i).startswith("ltcat_")]
        assert len(lt) == 8 and "ltcat_efeito" in lt


# --- Documentos já enviados
class TestDocsEnviados:
    def test_ajustar(self):
        r = {"documentos": [{"kind": "cnis"}, {"kind": "ppp"}], "achados": [{"nivel": "alerta", "texto": "Separe: CNIS com remunerações."},
                                                                          {"nivel": "alerta", "texto": "Separe: Carteira de trabalho."}]}
        out = de.ajustar(r, ["cnis", "ctps"])
        assert [d["kind"] for d in out["documentos"]] == ["ppp"]
        txts = [a["texto"] for a in out["achados"]]
        assert not any("Separe: CNIS" in t for t in txts)
        assert not any("Já estão na pasta do cliente" in t for t in txts)  # aviso único, no bloco documentos_enviados
        assert out["documentos_enviados"]
        assert out["documentos_enviados"] == ["CNIS (extrato do INSS)", "Carteira de Trabalho"]

    def test_acoes(self):
        out = de.acoes(["Anexar a CTPS com a data de saída", "Pedir acerto"], ["ctps"])
        assert not any(a.startswith("Anexar a CTPS") for a in out)
        assert any("termo de rescisão" in a for a in out)


# --- Tempo especial: relatório no estilo novo (_te_rel) gera PDF; resultado antigo sem LTCAT não quebra
class TestTePdf:
    def _o(self, com_ltcat=True):
        out = {"segurado": "TEST_Seg", "itens": [{"requisito": "Ruído acima de 85 dB", "documento": "PPP", "base_legal": "NR-15", "situacao": "Cumprido", "detalhe": "90 dB"}],
               "periodos": [{"empresa": "TEST_Emp", "inicio": "01/01/2000", "fim": "31/12/2010", "situacao": "Cumprido", "meses": 132}],
               "conclusao": {"possibilidade": "Possível", "tempo_especial": "11 anos", "fundamento": "x", "proximos_passos": ["Pedir no Meu INSS"]}}
        if com_ltcat:
            out["ltcat"] = {"enviado": True, "efeito": "Favorável", "motivo": "Confirma o PPP", "pontos": [{"texto": "Ruído 92 dB", "favoravel": True}]}
        return {"te_id": "te_TEST123456", "status": "pronto", "resultado": te.normalizar(out, False)}

    @pytest.mark.parametrize("com", [True, False])
    def test_te_rel_pdf(self, com):
        import server
        rel = server._te_rel(self._o(com))
        assert rel["ltcat"]["efeito"] == ("Favorável" if com else "Neutro")
        pdf = rp.gerar(rel, logo_png=server._logo_bytes(), cliente="TEST_Seg", cpf="52998224725", doc_id="#X", emissao="10/12/2026",
                       faixa="Relatório de tempo especial • PPP & LTCAT", provas=True)
        assert pdf[:4] == b"%PDF"

    def test_te_resultado_antigo_sem_ltcat(self):
        import server
        o = {"te_id": "te_OLD", "status": "pronto", "resultado": {"itens": [], "conclusao": {}}}
        rel = server._te_rel(o)
        assert rel["ltcat"]["enviado"] is False
        assert rp.gerar(rel, logo_png=None)[:4] == b"%PDF"


class TestServerHelpers:
    def test_vin_ia_dia_1(self):
        import server
        v = server._vin_ia([{"empregador": "TEST_X", "inicio": "01/03/2010", "fim": None, "ultima": "20/05/2014"}])[0]
        assert v["ultima"] == "2014-05-01" and v["fim"] is None

    def test_kinds_enviados_definido_uma_vez(self):
        # duas definições: a 2ª (motores/pasta do cliente) sobrescreve a 1ª, que só contava CNIS/PPP já lidos (analysis)
        src = open("/app/backend/server.py", encoding="utf-8").read()
        assert src.count("async def _kinds_enviados(") == 1, "_kinds_enviados redefinido: CNIS/PPP não lidos passam a contar como enviados"
