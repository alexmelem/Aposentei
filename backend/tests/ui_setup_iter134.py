"""UI setup iter134: reaproveita ui_setup_iter133 (consumidor TEST_ + escritório TEST_) e gera um recurso guiado (IA real) ainda não emitido.
Uso: python ui_setup_iter134.py setup | cleanup  (cleanup delega ao ui_setup_iter133)."""
import json, os, subprocess, sys
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE
HERE = os.path.dirname(os.path.abspath(__file__))
cmd = (sys.argv[1:] or ["setup"])[0]
if cmd != "setup":
    subprocess.run([sys.executable, os.path.join(HERE, "ui_setup_iter133.py"), "cleanup"], check=True)
    sys.exit(0)
subprocess.run([sys.executable, os.path.join(HERE, "ui_setup_iter133.py"), "setup"], check=True)
out = json.load(open("/tmp/it133_ui.json"))
tok = requests.post(f"{BASE}/auth/login", json={"email": out["email"], "password": "TEST_senha123"}, timeout=30).json()["session_token"]
h = {"Authorization": f"Bearer {tok}"}
relato = "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."
q = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": relato}, headers=h, timeout=200).json()
resp = {x["id"]: ("TEST_ 10/11/2026" if x["tipo"] == "texto" else x["opcoes"][0]["id"]) for x in q["perguntas"]}
r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": relato, "q_id": q["q_id"], "respostas": resp, "notas": {}, "observacoes": ""}, headers=h, timeout=280)
print(r.status_code, r.text[:200])
out.update({"token": tok, "peca_id": r.json().get("peca_id")})
json.dump(out, open("/tmp/it133_ui.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ("email", "o_email", "peca_id")}))
