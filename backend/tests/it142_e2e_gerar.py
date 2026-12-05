"""Iter142 E2E (IA real): consumidor TEST_ com carta de indeferimento + CNIS gera recurso guiado (slug recurso-negativa).
Uso: python it142_e2e_gerar.py <caso: idade|maternidade> <saida.json>. Se o ingress devolver 502/504 (timeout), aguarda a peça no banco.
Grava ids criados no JSON para limpeza (it142_e2e_gerar.py cleanup <saida.json>)."""
import json, os, sys, time, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
BASE = os.environ.get("IT142_BASE") or BASE  # diagnóstico do timeout do ingress: http://localhost:8001/api

RELATOS = {
    "idade": "TEST_ Recebi em 12/11/2026 a carta do INSS que indeferiu minha aposentadoria por idade urbana. A carta diz que falta carência: "
             "o INSS contou 160 contribuições, mas eu trabalhei com carteira assinada de 1995 a 2010 numa loja e esse vínculo não aparece todo no CNIS.",
    "rural": "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai.",
    "maternidade": "TEST_ Recebi em 12/11/2026 a carta do INSS que indeferiu meu salário-maternidade. Sou contribuinte individual e meu filho nasceu em 01/10/2026. "
                   "A carta diz que o pedido foi negado por falta de carência, porque eu só tinha 4 contribuições antes do parto.",
}


def cleanup(arq):
    out = json.load(open(arq))
    uid = out["uid"]
    for d in out.get("docs", []):
        DB.documents.delete_one({"doc_id": d})
    for col in ("servico_pedidos", "pecas", "notifications", "user_sessions", "documents", "peca_questionarios", "conferencias_motor", "lacunas_curadoria", "consumos", "peca_sugestoes"):
        DB[col].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleanup ok", uid)


def main(caso, arq):
    email = f"test_it142{caso[:3]}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ It142 {caso}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    uid = r.json()["user"]["user_id"]
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    out = {"email": email, "uid": uid, "docs": [], "caso": caso}
    json.dump(out, open(arq, "w"))
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_pd_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    for k in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        out["docs"].append(did)
    json.dump(out, open(arq, "w"))
    relato = RELATOS[caso]
    t0 = time.time()
    q = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": relato}, headers=h, timeout=280)
    print("questionario", q.status_code, round(time.time() - t0), "s")
    q = q.json()
    resp = {x["id"]: ("TEST_ 12/11/2026" if x["tipo"] == "texto" else x["opcoes"][0]["id"]) for x in q["perguntas"]}
    t0 = time.time()
    r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": relato, "q_id": q["q_id"], "respostas": resp, "notas": {}, "observacoes": ""}, headers=h, timeout=285)
    out["http_status"], out["http_seg"] = r.status_code, round(time.time() - t0)
    print("pecas", r.status_code, out["http_seg"], "s", r.text[:300] if r.status_code != 200 else "")
    pid = r.json().get("peca_id") if r.status_code == 200 else None
    if not pid and r.status_code in (502, 504):
        for _ in range(40):
            p = DB.pecas.find_one({"user_id": uid}, {"_id": 0, "peca_id": 1})
            if p:
                pid = p["peca_id"]
                break
            time.sleep(6)
        out["db_seg"] = round(time.time() - t0)
    out["peca_id"] = pid
    if pid:
        p = DB.pecas.find_one({"peca_id": pid}, {"_id": 0})
        out["texto"] = "\n".join(f"## {s['titulo']}\n" + "\n".join(s["paragrafos"]) for s in p["secoes"])
        out["teses_usadas"] = p.get("teses_usadas")
    else:
        out["erro"] = r.text[:2000]
    json.dump(out, open(arq, "w"), indent=1, ensure_ascii=False)
    print("FIM", pid, out.get("db_seg"))


if __name__ == "__main__":
    if sys.argv[1] == "cleanup":
        cleanup(sys.argv[2])
    else:
        main(sys.argv[1], sys.argv[2])
