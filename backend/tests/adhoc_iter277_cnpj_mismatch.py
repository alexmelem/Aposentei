"""Iter277 adhoc: depois de enviar o e-CNPJ do CNPJ X, o dono consegue trocar cnpj_autor para outro CNPJ Y (sem conferir o certificado)? Restaura no fim."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests  # noqa: E402
from test_iter277_integra_contador import IC, _cnpj  # noqa: E402

st = json.load(open("/tmp/ui277.json"))
h = {"Authorization": f"Bearer {st['token']}"}
e = requests.get(IC, headers=h, timeout=60).json()
orig = e["cnpj_autor"]
outro = _cnpj()
r = requests.put(IC, json={"cnpj_autor": outro, "confirmacoes": {"conta_serpro": True, "procuracao": True}}, headers=h, timeout=60)
d = r.json()
print("PUT outro cnpj:", r.status_code, "cnpj_autor==outro:", d.get("cnpj_autor") == outro, "cert.documento==orig:", (d.get("certificado") or {}).get("documento") == orig,
      "ecnpj ok:", next(x["ok"] for x in d["requisitos"] if x["id"] == "ecnpj"), "pronto:", d.get("pronto"))
requests.put(IC, json={"cnpj_autor": orig, "confirmacoes": {"conta_serpro": True, "procuracao": True}}, headers=h, timeout=60)
print("restaurado:", requests.get(IC, headers=h, timeout=60).json()["cnpj_autor"] == orig)
