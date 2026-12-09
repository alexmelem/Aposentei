"""Iter219 probe: brute-force whether 'Direito adquirido: proporcional (EC 20/1998)' can ever appear in simulacao.simular."""
import sys
from datetime import date
sys.path.insert(0, "/app/backend")
import simulacao as s

hoje = date(2026, 12, 10)
ec = date(2019, 11, 13)
print("meses 16/12/1998 -> 13/11/2019:", s._idade_meses(date(1998, 12, 16), ec))
for sexo in ("M", "F"):
    hits = []
    for tc_ec in range(0, 600, 1):
        tc_hoje = tc_ec + 85
        r = s.simular(sexo, date(1955, 1, 1), tc_hoje, tc_ec, hoje, True, 500000, "geral")
        if any(x["regra"] == "adq_proporcional" for x in r["regras"]):
            hits.append(tc_ec)
    print(sexo, "tc_na_ec (meses) com proporcional:", hits[:5], "total", len(hits))
