"""Etapa 13: revisão do benefício (RQ-071 a RQ-075)."""
import sys

sys.path.insert(0, "/app/backend")
import revisao as rv  # noqa: E402

DOC = {"documentos": sorted({d for h in rv.CATALOGO for d in h["documentos_exigidos"]})}  # todos os documentos da aba 10
MOTIVO = "A hipótese com maior diferença tem documento completo e será pedida."


def test_hipotese_sem_documento_depende_de_prova():
    assert rv.avaliar(rv.CATALOGO[0], {"valor_atual": "1000", "valor_revisto": "1200"})["estado"] == "depende_de_prova"


def test_sem_diferenca_com_diferenca_nao_apurada_ja_reconhecida_e_risco():
    h = rv.CATALOGO[0]
    assert rv.avaliar(h, {**DOC, "valor_atual": "1000", "valor_revisto": "1000"})["estado"] == "sem_diferenca"
    assert rv.avaliar(h, {**DOC, "valor_atual": "1000", "valor_revisto": "1100"})["estado"] == "com_diferenca"
    assert rv.avaliar(h, DOC)["estado"] == "nao_apurada"
    assert rv.avaliar(h, {"ja_reconhecida": True})["estado"] == "ja_reconhecida"
    r = rv.avaliar(h, {**DOC, "valor_atual": "1000", "valor_revisto": "900"})
    assert r["estado"] == "sem_diferenca" and r["risco_contra_segurado"]


def test_mapa_ordena_por_diferenca_nao_soma_e_nao_conclui_sem_decisao():
    dados = {"R1": {**DOC, "valor_atual": "1000", "valor_revisto": "1050"}, "R2": {**DOC, "valor_atual": "1000", "valor_revisto": "1300"}, "R3": {}}
    m = rv.mapa(rv.CATALOGO[:3], dados)
    assert [x["id"] for x in m["hipoteses"]] == ["R2", "R1", "R3"] and "total" not in m and not m["concluido"]
    assert not rv.mapa(rv.CATALOGO[:3], dados, {"escolha": "R2", "motivo": "curto"})["concluido"]
    assert rv.mapa(rv.CATALOGO[:3], dados, {"escolha": "R2", "motivo": MOTIVO})["concluido"]


def test_canal_consumidor_doze_sem_decisao_e_estorno_so_inconclusivo():
    c = rv.canal_consumidor({})
    assert len(c["hipoteses"]) == 12 and "decisao" not in c and c["linha_juridica"] and c["estorno"]
    c2 = rv.canal_consumidor({"R1": {**DOC, "valor_atual": "1000", "valor_revisto": "1000"}})
    assert not c2["estorno"]  # concluído sem diferença não gera estorno


def test_conferencia_por_tolerancia_sem_escolher_versao():
    r = rv.conferir({"rmi": "1500.00", "dib": "2020-01-01"}, {"rmi": "1500.40", "dib": "2020-01-02"}, {"rmi": "0.50"})
    sit = {x["campo"]: x["situacao"] for x in r["campos"]}
    assert sit == {"dib": "diverge", "rmi": "confere"} and r["versao_escolhida"] is None
