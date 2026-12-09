# Iter214: motores.planejamento (tempo especial por enquadramento/PPP + pedido de acerto CNIS) e requerimento_beneficio (valor estimado). Chamada direta, sem IA.
import sys
from datetime import date
import pytest
sys.path.insert(0, "/app/backend")
import motores  # noqa: E402

HOJE = date(2026, 12, 10)
BASE = {"sexo": "m", "nascimento": "10/05/1968", "tempo_anos": 30, "media_atual": 4000, "objetivo": "maior", "forma": "pro_labore", "contribuicao_atual": 3000, "simples": "sim"}


def plan(linhas, **kw):
    return motores.rodar("planejamento", {**BASE, **kw, "linhas": linhas}, HOJE)


def txt(r):
    return " || ".join(a.get("texto", "") for a in r.get("achados", []))


def rot(r):
    return [p for p in r.get("roteiro", [])]


def cenarios(r):
    return " || ".join(str(i) for b in r.get("blocos", []) or [] if b and "Influência" in str(b.get("titulo")) for i in b["itens"])


# --- Tempo especial por enquadramento
class TestEnquadramento:
    def test_soldador_1988_2005(self):
        r = plan([{"empresa": "TEST_Metal", "inicio": "01/02/1988", "fim": "10/10/2005", "funcao": "Soldador", "no_cnis": "sim"}])
        t = txt(r)
        print(t[:2500]); print(cenarios(r)[:1500])
        assert "Tempo especial por enquadramento" in t
        assert "Envie o PPP" in t

    def test_soldador_so_ate_1995_prova_enquadramento(self):
        r = plan([{"empresa": "TEST_Metal", "inicio": "01/02/1988", "fim": "28/04/1995", "funcao": "Soldador", "no_cnis": "sim"}])
        c = cenarios(r); t = txt(r)
        print(c[:1500])
        assert "por enquadramento da função, com a carteira" in c
        assert "Envie o PPP" not in t

    def test_enquadramento_entra_no_resultado_principal(self):
        # 'já usado no cálculo': o resultado com Soldador 1988-2005 sem PPP deve ser diferente do sem vínculo especial
        a = plan([{"empresa": "TEST_Metal", "inicio": "01/02/1988", "fim": "10/10/2005", "funcao": "Soldador", "no_cnis": "sim"}])
        b = plan([{"empresa": "TEST_Metal", "inicio": "01/02/1988", "fim": "10/10/2005", "funcao": "auxiliar administrativo", "no_cnis": "sim"}])
        ra = [x for x in a["resumo"]]; rb = [x for x in b["resumo"]]
        print("COM ENQ:", ra); print("SEM:", rb)
        assert ra != rb, "enquadramento (86 meses até 28/04/1995) não alterou o resultado principal"

    def test_frentista_so_ppp(self):
        r = plan([{"empresa": "TEST_Posto", "inicio": "01/03/2006", "fim": "01/03/2010", "funcao": "frentista", "no_cnis": "sim"}])
        t = txt(r)
        assert "Envie o PPP" in t
        assert "Tempo especial por enquadramento" not in t

    def test_funcao_comum_nada(self):
        r = plan([{"empresa": "TEST_Escr", "inicio": "01/02/1988", "fim": "10/10/2005", "funcao": "auxiliar administrativo", "no_cnis": "sim"}])
        t = txt(r)
        assert "enquadramento" not in t.lower().replace("até 28/04/1995, algumas", "")
        assert "Envie o PPP" not in t and "PPP" not in t

    def test_especial_nao_anula(self):
        r = plan([{"empresa": "TEST_Metal", "inicio": "01/02/1988", "fim": "10/10/2005", "funcao": "Soldador", "especial": "nao", "no_cnis": "sim"}])
        t = txt(r)
        assert "Tempo especial por enquadramento" not in t and "Envie o PPP" not in t


# --- Pedido de acerto do CNIS
class TestPedidoAcerto:
    def test_fora_cnis_e_divergencia(self):
        r = plan([{"empresa": "TEST_Fora", "inicio": "01/01/2000", "fim": "01/01/2002", "funcao": "vendedor", "no_cnis": "nao"},
                  {"empresa": "TEST_Div", "inicio": "01/01/2003", "fim": "01/01/2005", "funcao": "vendedor", "no_cnis": "sim", "divergencia": "fim no CNIS 01/06/2004"}])
        pr = [p for p in rot(r) if p.get("onde") == "Pedido pronto"]
        for p in pr: print(p["texto"])
        assert len(pr) == 2
        assert "inclusão do vínculo com a empresa TEST_Fora" in pr[0]["texto"] and "art. 19" in pr[0]["texto"]
        assert "correção das datas do vínculo com a empresa TEST_Div" in pr[1]["texto"]
        assert "função vendedor" in pr[0]["texto"] and "01/01/2000 a 01/01/2002" in pr[0]["texto"]

    def test_maximo_10(self):
        ls = [{"empresa": f"TEST_E{i}", "inicio": "01/01/2000", "fim": "01/01/2001", "no_cnis": "nao"} for i in range(13)]
        pr = [p for p in rot(plan(ls)) if p.get("onde") == "Pedido pronto"]
        assert len(pr) == 10

    def test_sem_problema_sem_pedido(self):
        pr = [p for p in rot(plan([{"empresa": "TEST_Ok", "inicio": "01/01/2000", "fim": "01/01/2001", "no_cnis": "sim"}])) if p.get("onde") == "Pedido pronto"]
        assert pr == []


# --- Requerimento de benefício: valor estimado
class TestRequerimento:
    def res(self, **d):
        return motores.rodar("requerimento_beneficio", d, HOJE)

    def test_tempo_homem_regras(self):
        r = self.res(beneficio="tempo", sexo="m", nascimento="05/03/1965", tempo_anos=34, media_atual=4000)
        rs = dict((x.get("rotulo"), x.get("valor")) for x in r["resumo"])
        assert rs.get("Valor estimado da aposentadoria", "").startswith("R$ ")
        nomes = [l[0] for l in r["tabela"]["linhas"]]
        assert any("pontos" in n.lower() for n in nomes) and any("idade" in n.lower() for n in nomes)
        assert "Estimativa com os documentos enviados" in txt(r)

    def test_valores_no_minimo_e_teto(self):
        mn, tt = motores.sm((HOJE.year, HOJE.month)), motores.teto((HOJE.year, HOJE.month))
        r = self.res(beneficio="idade", sexo="f", nascimento="05/03/1960", tempo_anos=15, media_atual=1000)
        vals = [l[3] for l in r["tabela"]["linhas"] if l[3].startswith("R$")]
        assert all(v == motores._brl(mn) for v in vals)
        r2 = self.res(beneficio="tempo", sexo="f", nascimento="05/03/1962", tempo_anos=40, media_atual=50000)
        assert all(v == motores._brl(tt) for v in [l[3] for l in r2["tabela"]["linhas"] if l[3].startswith("R$")])

    def test_sem_nascimento_alerta(self):
        r = self.res(beneficio="tempo", sexo="m", tempo_anos=35, media_atual=4000)
        assert "Envie o CNIS" in txt(r) and r.get("tabela") is None

    def test_sem_media_alerta(self):
        r = self.res(beneficio="tempo", sexo="m", tempo_anos=35)
        assert "Envie o CNIS" in txt(r)
        assert "Valor estimado" not in str(r["resumo"])

    @pytest.mark.parametrize("b", ["bpc", "pensao"])
    def test_bpc_pensao_sem_estimativa(self, b):
        if b not in motores.BENEFICIOS:
            pytest.skip(f"{b} não existe em BENEFICIOS: {list(motores.BENEFICIOS)}")
        r = self.res(beneficio=b, sexo="m", tempo_anos=35, media_atual=4000)
        assert "Valor estimado" not in str(r["resumo"]) and "Estimativa" not in txt(r) and "Envie o CNIS" not in txt(r)

    def test_esquema_campos(self):
        e = motores.esquema("requerimento_beneficio")
        cs = {c["id"]: c for c in e["campos"]}
        for k in ("sexo", "nascimento", "tempo_anos", "media_atual"):
            assert cs[k]["se"] == {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}
        assert "CNIS" in (motores.ESQUEMAS["requerimento_beneficio"].get("instrucao") or "")  # instrucao é só para a leitura (esquema público a remove)
