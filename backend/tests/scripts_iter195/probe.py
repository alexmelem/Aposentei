"""Probe iter195: textos de borda do planejamento (trimestral, pcd nao_sei vazio, PPP misto, campos escondidos enviados direto)."""
import sys
from datetime import date
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import motores as M  # noqa: E402
import enquadramento  # noqa: E402,F401

H = date.today()
P = {"sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "objetivo": "custo", "forma": "autonomo"}


def bl(r, p):
    return next((b for b in r["blocos"] if b["titulo"].startswith(p)), None)


r = M.rodar("planejamento", {**P, "periodicidade_pag": "trimestral"}, H)
b = bl(r, "Simulação")
print("TRIM:", b["titulo"], [i["rotulo"] for i in b["itens"]])
print("  atenção:", next((i["valor"] for i in b["itens"] if i["rotulo"] == "Atenção"), None))
r = M.rodar("planejamento", {**P, "pcd": "nao_sei"}, H)
print("NAOSEI vazio:", [a["texto"][:160] for a in r["achados"] if "grau" in a["texto"].lower()])
L1 = {"empresa": "A", "inicio": "1995-01-01", "fim": "2005-12-31", "funcao": "soldador", "especial": "sim", "ppp": "enviar"}
L2 = {"empresa": "B", "inicio": "2006-01-01", "fim": "2015-12-31", "funcao": "soldador", "especial": "sim", "ppp": "sem"}
r = M.rodar("planejamento", {**P, "linhas": [L1, L2]}, H)
print("PPP ressalva:", [a["texto"] for a in r["achados"] if a["texto"].startswith("Ressalva")])
print("PPP bloco:", bl(r, "Com e sem")["itens"])
# campos escondidos enviados direto pela API
a = M.rodar("planejamento", {**P, "pcd": "nao"}, H)
b2 = M.rodar("planejamento", {**P, "pcd": "nao", "pcd_cuidados": "depende", "pcd_locomocao": "depende", "pcd_trabalho": "depende", "pcd_laudo": "2000-01-01"}, H)
print("pcd=nao + pcd_* hidden same result:", a["resumo"] == b2["resumo"])
c1 = M.rodar("planejamento", {**P, "forma": "autonomo"}, H)
c2 = M.rodar("planejamento", {**P, "forma": "autonomo", "simples": "sim"}, H)
print("autonomo + simples hidden same:", c1["resumo"] == c2["resumo"])
d1 = M.rodar("planejamento", {**P, "objetivo": "maior"}, H)
d2 = M.rodar("planejamento", {**P, "objetivo": "maior", "valor_desejado": 3000}, H)
print("maior + valor_desejado hidden same:", d1["resumo"] == d2["resumo"])
e1 = M.rodar("planejamento", {**P, "categoria_reduzida": "nao"}, H)
e2 = M.rodar("planejamento", {**P, "categoria_reduzida": "nao", "reduzida_anos": 20}, H)
print("categoria nao + reduzida_anos hidden same:", e1["resumo"] == e2["resumo"])
# enquadramento: comércio com ISS escondido
f1 = M.rodar("enquadramento", {"atividade": "comercio", "regime_atual": "presumido", "receita_12m": 2000000, "folha_12m": 200000}, H)
f2 = M.rodar("enquadramento", {"atividade": "comercio", "regime_atual": "presumido", "receita_12m": 2000000, "folha_12m": 200000, "iss_municipal": 5, "anexo_declarado": "V", "aliquota_aplicada": 20}, H)
print("enq comercio+presumido hidden iss/anexo same:", f1["resumo"] == f2["resumo"], [x["texto"][:90] for x in f2["achados"] if x not in f1["achados"]])
from datetime import timedelta
ISE = {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "2022-03-15", "linhas": [{"ano": 2022, "ir_retido": 6000}, {"ano": 2023, "ir_retido": 7000}]}
for sit in ("normal", "malha", "intimacao"):
    r = M.rodar("isencao_ir", {**ISE, "situacao_receita": sit, "prazo_exigencia": (H + timedelta(days=3)).isoformat()}, H)
    b = bl(r, "Exigências")
    print("ISE", sit, [i["valor"][:1] for i in b["itens"]], [i["rotulo"] for i in b["itens"]])
