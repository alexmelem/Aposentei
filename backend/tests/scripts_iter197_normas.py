"""Iter197: lista os passos do roteiro sem citação de norma (planejamento, teto, enquadramento, isenção)."""
import re
import sys
from datetime import date

sys.path.insert(0, "/app/backend")
import motores as m  # noqa: E402
import enquadramento  # noqa: E402,F401

NORMA = re.compile(r"\((?:[^)]*?)(Lei|LC|EC|Decreto|CTN|IN |Res\.|Portaria|art\.)", re.I)
H = date(2026, 12, 8)
casos = {
    "planejamento": m.planejamento({"nascimento": "10/03/1975", "sexo": "m", "tempo_anos": "25", "media_atual": "5000", "objetivo": "maior", "forma": "autonomo",
                                    "linhas": [{"empresa": "X", "inicio": "01/01/2000", "fim": "01/01/2003", "funcao": "vendedor", "especial": "nao", "no_cnis": "nao"}]}, H),
    "teto": m.restituicao_teto({"situacao_receita": "intimacao", "linhas": [{"competencia": "01/2026", "remuneracao": "8000", "descontado": "900"},
                                                                             {"competencia": "01/2026", "remuneracao": "5000", "descontado": "500"}]}, H),
    "enq_presumido": enquadramento.enquadramento({"atividade": "servico_iii", "regime_atual": "presumido", "receita_12m": "900000", "folha_12m": "200000", "lucros_mes": "60000"}, H),
    "isencao": m.isencao_ir({"doenca": list(m.DOENCAS)[0], "data_laudo": "01/01/2024", "linhas": [{"ano": "2026", "ir_retido": "3000", "rendimento": "50000"}]}, H),
}
for k, r in casos.items():
    sem = [f"{p.get('titulo')}: {p['texto'][:90]}" for p in r["roteiro"] if not NORMA.search(p["texto"])]
    print(k, len(r["roteiro"]), "passos; sem norma:", sem)
    if k == "planejamento":
        print("  blocos:", [b["titulo"] for b in r.get("blocos") or []])
