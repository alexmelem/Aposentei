# iter445 UI: 2 clientes TEST_ (A sem docs, B com PPP na consulta do mapa especial e CTPS lida no Tempo); "clean" apaga só o que criou
import io
import json
import os
import sys
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OFF, F, EMP = "of_demo_escritorio", "/tmp/iter445.json", "TEST_Metalurgica Alfa"


def pdf(txt):
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b); y = 800
    for ln in txt.split("\n"):
        c.drawString(40, y, ln); y -= 16
    c.save(); return b.getvalue()


r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30)
tok = r.json()["session_token"]; H = {"Authorization": f"Bearer {tok}"}
requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30)
if sys.argv[1] == "setup":
    d = {"token": tok}
    for k, nome in (("a", "TEST_Alexandre Carlos i445"), ("b", "TEST_Cleonardo Souza i445")):
        cli = requests.post(f"{API}/office/clients", headers=H, json={"name": nome}, timeout=30).json()["client_id"]
        cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"TEST_i445 caso {k}"}, timeout=30).json()["case_id"]
        d[k] = {"cli": cli, "caso": cs, "nome": nome}
    c = requests.post(f"{API}/office/consultas/servico/mapa-tecnico-tempo-especial/arquivos", headers=H, data={"case_id": d["b"]["caso"], "kind": "ppp"},
                      files={"f": ("TEST_ppp_cleonardo.pdf", pdf("PPP Cleonardo " + uuid.uuid4().hex), "application/pdf")}, timeout=60).json()
    d["consulta"] = c.get("consulta_id")
    b = pdf(f"CARTEIRA DE TRABALHO - CTPS\nTitular: {d['b']['nome']}\nEmpregador: {EMP}\nCargo: Torneiro mecanico\nAdmissao: 01/01/2000\nSaida: 31/12/2005\nAnotacoes do contrato de trabalho registradas. {uuid.uuid4().hex}")
    doc = requests.post(f"{API}/office/clients/{d['b']['cli']}/docs", headers=H, files={"file": ("TEST_ctps_cleonardo.pdf", b, "application/pdf")}, data={"kind": "ctps"}, timeout=60).json()["doc_id"]
    db.office_client_docs.update_one({"doc_id": doc}, {"$set": {"leitura_tempo": {"titular_nome": d["b"]["nome"], "vinculos": [{"inicio": "01/01/2000", "fim": "31/12/2005", "empregador": EMP}]}}})
    print("ler", requests.post(f"{API}/casos/{d['b']['caso']}/tempo-docs/{doc}/ler", headers=H, timeout=120).status_code)
    d["doc"] = doc
    json.dump(d, open(F, "w")); print(json.dumps(d))
else:
    d = json.load(open(F))
    for k in ("a", "b"):
        db.consultas.delete_many({"office_id": OFF, "case_id": d[k]["caso"]})
        db.casos_periodos.delete_many({"caso_id": d[k]["caso"]})
        db.office_client_docs.delete_many({"office_id": OFF, "client_id": d[k]["cli"]})
        print(requests.delete(f"{API}/office/cases/{d[k]['caso']}", headers=H, timeout=30).status_code,
              requests.delete(f"{API}/office/clients/{d[k]['cli']}", headers=H, timeout=30).status_code)
