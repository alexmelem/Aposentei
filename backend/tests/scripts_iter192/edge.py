import sys
from datetime import date
sys.path.insert(0, "/app/backend")
import motores as M

hoje = date.today()
base = {"sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000}
for k, extra in {
    "pcd_sem_laudo": {"pcd": "grave"},
    "ppp_sem_anos": {"especial": "ppp"},
    "laudo_futuro": {"pcd": "leve", "pcd_laudo": "2030-01-01"},
    "rural_10": {"categoria_reduzida": "rural", "reduzida_anos": 10},
    "prof_sem_anos": {"categoria_reduzida": "professor"},
    "fem_ppp15_g15": {"sexo": "f", "especial": "ppp", "especial_anos": 15, "grau_especial": "15"},
    "cat_30anos": {"especial": "categoria", "especial_anos": 30},
    "laudo_br": {"pcd": "moderada", "pcd_laudo": "01/01/2005"},
}.items():
    try:
        r = M.planejamento({**base, **extra}, hoje)
        it = r["blocos"][1]["itens"]
        print("==", k, "| Aposenta em", r["resumo"][0]["valor"], "| Faltam", r["resumo"][1]["valor"])
        for x in it:
            print("   ", x["rotulo"], "=>", x["valor"])
        print("   achados extra:", [a["texto"][:90] for a in r["achados"] if any(w in a["texto"] for w in ("PPP", "laudo", "Magist", "rural", "Convers", "deficiên"))])
    except Exception as e:
        print("==", k, "EXC", type(e).__name__, e)
