"""Helper (iter135): confere a base curada carregada (fora de uso, BE-09/BE-10, LC 142/2013 em 04_atos)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import base_curada  # noqa: E402

b = base_curada.carregar()
idx = {i["codigo"]: i for i in b.get("indice") or []}
atos = json.dumps(b.get("atos") or b.get("04_atos") or "", ensure_ascii=False, default=str)
out = {
    "fora_de_uso": sorted(base_curada.fora_de_uso(b)),
    "BE-09": {k: idx.get("BE-09", {}).get(k) for k in ("tese", "estado_tese", "estado_ficha")},
    "BE-10": {k: idx.get("BE-10", {}).get(k) for k in ("tese", "estado_tese", "estado_ficha")},
    "keys": sorted(b.keys()),
    "lc142_em_atos": ("142/2013" in atos) or ("142, de 2013" in atos),
}
print(json.dumps(out, ensure_ascii=False))
