# Checagem direta: entrega_pdf.gerar (PDF de entrega do espaço) usa o modelo Legal Design e não cai no simples
import os, subprocess, sys, uuid
sys.path.insert(0, "/app/backend")
import entrega_pdf as ep

blocos = [("TEST Resultado", ["TEST linha A " * 30] * 40), ("TEST Próximos passos", ["TEST passo 1", "TEST passo 2"])]
for nome in ("TEST_ Contabilidade Alfa", "Aposentei!"):
    pdf = ep.gerar(nome, "TEST Relatório técnico", "TEST aviso", blocos, {"versao": 1, "base": "2026.12", "hash": "abc123", "data": "01/12/2026 10:00"})
    p = f"/tmp/ep_{uuid.uuid4().hex[:6]}.pdf"
    open(p, "wb").write(pdf)
    t = " ".join(subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout.split())
    os.remove(p)
    import re
    pags = re.findall(r"Página (\d+) de (\d+)", t)
    print(nome, "| bytes", len(pdf), "| paginas X de Y:", pags[:3], "| topo AP:", "LEGAL DESIGN & INTELIGÊNCIA PREVIDENCIÁRIA" in t.upper(),
          "| marca escritorio:", nome.upper() in t.upper(), "| rodape LD:", "Legal Design" in t, "| simples?:", bool(re.search(r"Página \d+(?! de)", t)) and not pags)
