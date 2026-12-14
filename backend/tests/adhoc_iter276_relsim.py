# Iter276 adhoc: relatório da simulação (usuário UI) — tempo da simulação x tempo do quadro no mesmo PDF.
import io, json, os, re, requests
from dotenv import load_dotenv
from pypdf import PdfReader
from pymongo import MongoClient
load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
d = json.load(open("/tmp/ui276.json")); s = requests.Session(); s.headers.update({"Authorization": f"Bearer {d['tok']}"})
sim = db.simulacoes.find_one({"user_id": d["uid"]}, {"_id": 0, "entrada": 1, "resultado": 1})
r = s.post(f"{API}/relatorio", json={"titulo": "TEST Simulação", "servico": "simulacao", "linhas": ["TEST"], "dados": json.loads(json.dumps(sim, default=str))}, timeout=60).json()
x = s.get(f"{API}/relatorio/{r['rel_id']}/pdf", timeout=180)
txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(x.content)).pages)
print(x.status_code, "tempos citados:", sorted(set(re.findall(r"3[45] ?a(?:nos)?(?: e)? ?\d+ ?m(?:eses)?", txt))))
print("cenarios:", "Com e sem cada tipo" in txt)
db.relatorios.delete_one({"rel_id": r["rel_id"], "user_id": d["uid"]})
for pat in ("35 anos", "34 anos", "Tempo de contribuição"):
    i = txt.find(pat); print(pat, "->", txt[max(0, i-60):i+80].replace("\n", " | ") if i >= 0 else "n/a")
