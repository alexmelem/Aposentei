"""Iter276: prova lida (declaração de magistério e laudo) confirma o tipo; tempo das regras = quadro; cenários no PDF."""
import json, os, subprocess, time, io
import requests
from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
SETUP = "/app/backend/tests/ui_setup_iter274.py"


def pdf(linhas):
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=A4); y = 800
    for l in linhas:
        c.drawString(50, y, l); y -= 18
    c.save(); return b.getvalue()


subprocess.run(["python", SETUP, "setup"], check=True)
d = json.load(open("/tmp/ui274.json"))
s = requests.Session(); s.headers.update({"Authorization": f"Bearer {d['tok']}"})
try:
    q = s.get(f"{API}/tempo/quadro", timeout=60).json()
    print("antes", [(p["tipo"], p["origem"], p.get("confirmado")) for p in q["quadro"]["periodos"]])
    dec = pdf(["DECLARACAO", "Declaramos que TEST It274 exerceu o cargo de PROFESSOR na educacao basica (ensino fundamental)",
               "na TEST ESCOLA ESTADUAL, no periodo de 01/01/2006 a 31/12/2024, em funcoes de magisterio."])
    r = s.post(f"{API}/upload", files={"file": ("declaracao.pdf", dec, "application/pdf")}, data={"kind": "declaracao_magisterio"}, timeout=60)
    print("upload", r.status_code)
    lau = pdf(["LAUDO MEDICO", "Paciente TEST It274 apresenta deficiencia fisica de grau moderado (CID T90)", "com inicio em 10/03/2010."])
    r = s.post(f"{API}/upload", files={"file": ("laudo.pdf", lau, "application/pdf")}, data={"kind": "laudo"}, timeout=60)
    print("upload laudo", r.status_code)
    for _ in range(18):
        time.sleep(5)
        q = s.get(f"{API}/tempo/quadro", timeout=60).json()
        ps = q["quadro"]["periodos"]
        if any(p["origem"] == "documento" for p in ps) and all(p["origem"] != "sugerido" or p["tipo"] == "comum" for p in ps[1:]):
            break
    print("depois", [(p["descricao"], p["tipo"], p["origem"], p.get("grau"), p["motivo"][:60]) for p in ps])
    print("provas", [(p["tipo"], p["tem"]) for p in q["provas"]])
    print("cenarios", [(c["rotulo"], c["situacao"]) for c in q["cenarios"]])
    tot = q["quadro"]["totais"][0]["simples"]
    rg = s.get(f"{API}/conference/{d['cid']}/regras", timeout=60).json()
    print("tempo quadro", tot, "| regras", [x for r in rg.get("regras_analise") or [] for x in (r.get("nao_cumpridos") or []) + [str(i) for i in r.get("itens") or []] if "contribui" in x.lower()][:3])
    r = s.get(f"{API}/conference/{d['cid']}/pdf", timeout=120)
    print("pdf", r.status_code, r.headers.get("content-type"), len(r.content))
    open("/tmp/conf276.pdf", "wb").write(r.content)
finally:
    subprocess.run(["python", SETUP, "cleanup"], check=True)
