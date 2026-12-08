import sys, json
from datetime import date
sys.path.insert(0, "/app/backend")
import motores as M

hoje = date.today()
base = {"sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000, "objetivo": "meta", "forma": "pro_labore", "simples": "s"}
casos = {
    "nada": {},
    "ppp15": {"especial": "ppp", "especial_anos": 15, "grau_especial": "25"},
    "cat": {"especial": "categoria", "especial_anos": 8, "especial_funcao": "TEST_Soldador"},
    "pcd": {"pcd": "moderada", "pcd_laudo": "2005-01-01"},
    "prof": {"categoria_reduzida": "professor", "reduzida_anos": 20},
}
for k, extra in casos.items():
    r = M.planejamento({**base, **extra}, hoje)
    print("=====", k)
    print("RES:", [x for x in r.get("resumo", r.get("itens", []))][:3] if isinstance(r, dict) else r)
    print("KEYS:", list(r.keys()))
    bl = r.get("blocos") or []
    print("BLOCO1:", bl[1]["titulo"] if len(bl) > 1 else None)
    for it in bl[1]["itens"]:
        print("   ", it)
    for a in r.get("achados", []):
        if any(w in json.dumps(a, ensure_ascii=False) for w in ("PPP", "28/04/1995", "laudo", "Magist", "Data provável", "Convers")):
            print("  A:", a)
    print("  PASSOS:", [p.get("titulo") or p for p in r.get("passos", r.get("roteiro", []))])
