# Iter264 probe: só contagens do CNIS real (sem dados pessoais)
import sys
from collections import Counter
sys.path.insert(0, "/app/backend")
from pypdf import PdfReader
import cnis_texto, ficha_cliente
from datetime import date

r = PdfReader("/tmp/real/cnis.pdf")
lay = "\n".join((p.extract_text(extraction_mode="layout") or "") for p in r.pages)
pl = "\n".join((p.extract_text() or "") for p in r.pages)
print("paginas", len(r.pages), "len layout", len(lay), "len plain", len(pl), "e_cnis", cnis_texto.e_cnis(pl), cnis_texto.e_cnis(lay))
c = cnis_texto.ler(lay)
print("vinculos", len(c["vinculos"]), "comps", sum(len(v["remuneracoes"]) for v in c["vinculos"]))
print("sem fim", sum(1 for v in c["vinculos"] if not v["fim"]), "sem fim com ultima", sum(1 for v in c["vinculos"] if not v["fim"] and v["ultima"]))
print("sem ultima", sum(1 for v in c["vinculos"] if not v["ultima"]), "sem inicio", sum(1 for v in c["vinculos"] if not v["inicio"]))
ind = Counter(t for v in c["vinculos"] for t in v["indicadores"])
rind = Counter(t for v in c["vinculos"] for x in v["remuneracoes"] for t in x["indicadores"])
print("ind vinculos", dict(ind))
print("ind rem", dict(rind))
print("tipos", Counter(v["tipo"] for v in c["vinculos"]))
print("emp vazio", sum(1 for v in c["vinculos"] if not v["empregador"].strip()))
print("rem por vinculo", [len(v["remuneracoes"]) for v in c["vinculos"]])
print("pgto", sum(1 for v in c["vinculos"] for x in v["remuneracoes"] if x.get("data_pagamento")))
s = cnis_texto.para_simulacao(c)
print("sim rems", len(s["remuneracoes"]), "vins", len(s["vinculos"]))
a = ficha_cliente.analisar(c, date(2026, 12, 1))
print("tempo_total", a["tempo_total"], "tc_meses", a["tc_meses"], "vins", len(a["vinculos"]), "pend", a["pendencias"])
c2 = cnis_texto.ler(pl)
print("plain parse", None if not c2 else (len(c2["vinculos"]), sum(len(v["remuneracoes"]) for v in c2["vinculos"])))
