"""Iter298 debug: imprime numero/grupo_ordem/grupo/slug do /espaco/servicos para empresa, contabil e escritorio (cria e apaga contas TEST_)."""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_iter298_v6_fiscal_servicos as t  # noqa: E402

cs = {k: t._novo(k) for k in sys.argv[1:] or ("empresa", "contabil", "escritorio")}
try:
    for k, c in cs.items():
        sv = requests.get(f"{t.API}/espaco/servicos", headers=c["h"], timeout=30).json()["servicos"]
        print("=====", k, len(sv))
        for x in sv:
            print(x["numero"], x["grupo_ordem"], x["grupo"], x["slug"], "pode" if x.get("pode") else "OFF", x.get("creditos"), x.get("funcao") or "", x.get("outro_perfil") or "")
finally:
    for c in cs.values():
        t.seed.apagar(c["uid"], [c["oid"]])
