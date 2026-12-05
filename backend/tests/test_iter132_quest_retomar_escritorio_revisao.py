"""Iter132: questionário com fonte, retomar (progresso/aberto), questionário no escritório e revisão automática com documento novo.
IA real. Limpa só os ids criados aqui."""
import io
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

CODE = re.compile(r"\b(PR|CF|BE|PAR|D|AL|GR)-\d{2}\b")
DOC_PALAVRA = [("cnis", "cnis"), ("ppp", "ppp"), ("carteira", "ctps"), ("ctps", "ctps"), ("laudo", "laudo"), ("carta", "carta_inss"), ("decisão", "carta_inss"),
               ("exig", "carta_inss"), ("junta", "decisao_junta"), ("extrato", "extrato_pagamento")]
CRIADOS = {"users": [], "docs": [], "pedidos": [], "offices": [], "consumos": []}
EST = {}
RELATO = "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."


def _sem_codigos(obj, onde):
    s = json.dumps(obj, ensure_ascii=False)
    m = CODE.search(s)
    assert not m, f"{onde}: código interno {m.group(0) if m else ''} em ...{s[max(0, (m.start() if m else 0) - 100):(m.end() if m else 0) + 40]}"


def _novo(tag):
    email = f"test_it132{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ It132 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    return {"h": h, "uid": uid, "email": email}


def _doc(uid, kind):
    did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
    DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
    CRIADOS["docs"].append(did)


def _cliente(tag):
    c = _novo(tag)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=c["h"], timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=c["h"], timeout=30)
    return c


def _responder(qpub, qdb, prefer_pontos=True):
    dbq = {p["id"]: p for p in qdb["perguntas"]}
    resp = {}
    for q in qpub["perguntas"]:
        if q["tipo"] == "texto":
            resp[q["id"]] = "TEST_ 10/11/2026"
        else:
            ops = dbq[q["id"]]["opcoes"]
            o = next((x for x in ops if x["pontos"]), ops[0]) if prefer_pontos else ops[0]
            resp[q["id"]] = o["id"]
    return resp


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for oid in CRIADOS["offices"]:
        for c in ("office_clients", "office_members", "office_cases", "case_events", "peca_questionarios", "consumos"):
            DB[c].delete_many({"office_id": oid})
        for pid in DB.pecas.distinct("peca_id", {"office_id": oid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        DB.pecas.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for p in CRIADOS["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for u in CRIADOS["users"]:
        DB.servico_pedidos.delete_many({"user_id": u})
        for pid in DB.pecas.distinct("peca_id", {"user_id": u}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for col in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_questionarios", "peca_sugestoes", "acesso_sessoes"):
            DB[col].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})


@pytest.fixture(scope="module")
def cli():
    c = _cliente("c")
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": c["uid"], "slug": "recurso-negativa", "status": "pago", "centavos": 1, "nome": "TEST_", "created_at": datetime.now(timezone.utc)})
    CRIADOS["pedidos"].append(pid)
    for k in ("cnis", "carta_inss"):  # G2; ppp/ctps/laudo etc. ficam faltando para a revisão automática
        _doc(c["uid"], k)
    return c


@pytest.fixture(scope="module")
def outro():
    return _cliente("o")


def _escritorio(tag):
    d = _novo(tag)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=d["h"], timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": f"TEST_ Escritorio 132 {tag}"}, headers=d["h"], timeout=30)
    assert r.status_code == 200, r.text
    d["office_id"] = r.json()["office_id"]
    CRIADOS["offices"].append(d["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=d["h"], timeout=30)
    c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_ caso 132"}, headers=d["h"], timeout=30)
    assert c.status_code == 200, c.text
    d["case_id"] = c.json()["case_id"]
    return d


@pytest.fixture(scope="module")
def esc():
    return _escritorio("e1")


@pytest.fixture(scope="module")
def esc2():
    return _escritorio("e2")


# --- Revisão automática ao chegar documento que faltava
def _upload(h, kind):
    r = requests.post(f"{BASE}/upload", files={"file": (f"TEST_{kind}.pdf", io.BytesIO(b"%PDF-1.4 TEST_ documento"), "application/pdf")}, data={"kind": kind}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])
    return r.json()


def _faltam(peca_id):
    raw = DB.pecas.find_one({"peca_id": peca_id}, {"_id": 0})
    return raw, {k for x in raw.get("pontos") or [] if x["estado"] != "sustentado" for w, k in DOC_PALAVRA if w in (x.get("documento") or "").lower()}



# --- Cliente: questionário com fonte (mesma classe da revisão automática, por causa do xdist), retomar, conclusão
class TestClienteRetomar:
    def test_gera_com_fonte(self, cli):
        t = time.time()
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": RELATO}, headers=cli["h"], timeout=200)
        assert r.status_code == 200, r.text
        d = r.json()
        print(f"questionario {time.time() - t:.0f}s, {len(d['perguntas'])} perguntas")
        EST["q"] = d
        assert d["q_id"].startswith("pq_") and "progresso" in d and d["etapas"]
        assert 3 <= len(d["perguntas"]) <= 15
        assert all("fonte" in q for q in d["perguntas"])
        com_fonte = [q["fonte"] for q in d["perguntas"] if q["fonte"]]
        print("fontes:", com_fonte[:5])
        assert com_fonte, "nenhuma pergunta com fonte"
        _sem_codigos(d, "questionario")
        EST["qdb"] = DB.peca_questionarios.find_one({"q_id": d["q_id"]}, {"_id": 0})

    def test_aberto_inicial(self, cli):
        r = requests.get(f"{BASE}/pecas/questionario/aberto", params={"slug": "recurso-negativa", "grau": "primeiro_grau"}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        a = r.json()["aberto"]
        assert a and a["q_id"] == EST["q"]["q_id"]
        _sem_codigos(a, "aberto")

    def test_progresso_e_aberto(self, cli):
        q0 = EST["q"]["perguntas"]
        resp = {q0[0]["id"]: (q0[0]["opcoes"][0]["id"] if q0[0]["opcoes"] else "TEST_ x")}
        body = {"passo": 2, "respostas": resp, "notas": {q0[0]["id"]: "TEST_ nota"}, "observacoes": "x"}
        r = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/progresso", json=body, headers=cli["h"], timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
        a = requests.get(f"{BASE}/pecas/questionario/aberto", params={"slug": "recurso-negativa", "grau": "primeiro_grau"}, headers=cli["h"], timeout=30).json()["aberto"]
        assert a["progresso"] == body, a["progresso"]

    def test_progresso_invalido(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/progresso", json={"passo": 99}, headers=cli["h"], timeout=30)
        assert r.status_code == 422, r.text

    def test_outro_usuario(self, outro):
        r = requests.get(f"{BASE}/pecas/questionario/aberto", params={"slug": "recurso-negativa"}, headers=outro["h"], timeout=30)
        assert r.status_code == 200 and r.json()["aberto"] is None, r.text
        r2 = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/progresso", json={"passo": 1}, headers=outro["h"], timeout=30)
        assert r2.status_code == 404, r2.text

    def test_gera_peca_conclui(self, cli):
        resp = _responder(EST["q"], EST["qdb"])
        EST["resp"] = resp
        t = time.time()
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "q_id": EST["q"]["q_id"], "respostas": resp, "notas": {}, "observacoes": "TEST_ obs"},
                          headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        print(f"peca {time.time() - t:.0f}s")
        EST["peca"] = r.json()
        assert "questionario" not in EST["peca"]
        _sem_codigos({k: v for k, v in EST["peca"].items() if k not in ("peca_id", "user_id")}, "peca")
        a = requests.get(f"{BASE}/pecas/questionario/aberto", params={"slug": "recurso-negativa", "grau": "primeiro_grau"}, headers=cli["h"], timeout=30).json()
        assert a["aberto"] is None, a
        assert DB.peca_questionarios.find_one({"q_id": EST["q"]["q_id"]})["concluido"] is True
        r2 = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/progresso", json={"passo": 1}, headers=cli["h"], timeout=30)
        assert r2.status_code == 404, r2.text

    def test_get_pecas_sem_questionario(self, cli):
        r = requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30)
        assert r.status_code == 200
        for p in r.json():
            assert "questionario" not in p
            _sem_codigos({k: v for k, v in p.items() if k not in ("peca_id", "user_id")}, "GET /pecas")


    def test_doc_que_falta_gera_versao(self, cli):
        if "peca" not in EST:
            pytest.skip("sem peça")
        raw, faltam = _faltam(EST["peca"]["peca_id"])
        print("pontos:", [(x["estado"], x.get("documento")) for x in raw.get("pontos") or []], "faltam:", faltam)
        if not faltam:
            pytest.skip("peça sem ponto com documento faltando")
        k = sorted(faltam - {"carta_inss"} or faltam)[0]
        EST["kind"] = k
        _upload(cli["h"], "outros")  # tipo que não falta: não gera nada
        _upload(cli["h"], k)
        novo = None
        for _ in range(28):
            time.sleep(10)
            novo = DB.pecas.find_one({"user_id": cli["uid"], "auto": True}, {"_id": 0})
            if novo:
                break
        assert novo, f"nenhuma versão automática após upload de {k}"
        assert novo["versao"] == raw["versao"] + 1 and novo["base_peca_id"] == raw["peca_id"]
        assert novo["questionario"]["respostas"] == raw["questionario"]["respostas"]
        EST["auto"] = novo
        time.sleep(15)
        n = DB.notifications.find_one({"user_id": cli["uid"], "title": "Seu recurso foi atualizado"})
        assert n, "sem notificação 'Seu recurso foi atualizado'"
        assert DB.pecas.count_documents({"user_id": cli["uid"]}) == 2, "o upload 'outros' também gerou versão?"
        r = requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30)
        p = next(x for x in r.json() if x["peca_id"] == novo["peca_id"])
        assert p.get("auto") is True and "questionario" not in p
        _sem_codigos({k: v for k, v in p.items() if k not in ("peca_id", "user_id", "base_peca_id")}, "GET /pecas auto")

    def test_validada_so_notifica(self, cli):
        if "auto" not in EST:
            pytest.skip("sem versão automática")
        raw, faltam = _faltam(EST["auto"]["peca_id"])
        if not faltam:
            pytest.skip("versão automática sem documento faltando")
        DB.pecas.update_one({"peca_id": raw["peca_id"]}, {"$set": {"validada": {"em": datetime.now(timezone.utc), "por": "TEST_"}}})
        _upload(cli["h"], sorted(faltam)[0])
        n = None
        for _ in range(14):
            time.sleep(10)
            n = DB.notifications.find_one({"user_id": cli["uid"], "title": "Documento novo recebido"})
            if n:
                break
        assert n, "sem notificação 'Documento novo recebido'"
        assert DB.pecas.count_documents({"user_id": cli["uid"]}) == 2


# --- Escritório
class TestEscritorio:
    def test_relato_curto(self, esc):
        r = requests.post(f"{BASE}/office/cases/{esc['case_id']}/pecas/questionario", json={"slug": "recurso-indeferimento", "relato": "curto"}, headers=esc["h"], timeout=30)
        assert r.status_code == 422 and "relato_curto" in r.text, r.text

    def test_gera(self, esc):
        r = requests.post(f"{BASE}/office/cases/{esc['case_id']}/pecas/questionario", json={"slug": "recurso-indeferimento", "relato": RELATO}, headers=esc["h"], timeout=200)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["oq"] = d
        assert 3 <= len(d["perguntas"]) <= 15
        EST["oqdb"] = DB.peca_questionarios.find_one({"q_id": d["q_id"]}, {"_id": 0})
        assert EST["oqdb"]["office_id"] == esc["office_id"] and EST["oqdb"]["case_id"] == esc["case_id"]

    def test_avaliar_progresso_aberto(self, esc):
        base = f"{BASE}/office/cases/{esc['case_id']}/pecas/questionario"
        r = requests.post(f"{base}/{EST['oq']['q_id']}/avaliar", json={"respostas": {}}, headers=esc["h"], timeout=30)
        assert r.status_code == 200 and r.json()["completo"] is False, r.text
        body = {"passo": 1, "respostas": {}, "notas": {}, "observacoes": "TEST_ esc"}
        r = requests.post(f"{base}/{EST['oq']['q_id']}/progresso", json=body, headers=esc["h"], timeout=30)
        assert r.status_code == 200, r.text
        a = requests.get(f"{base}/aberto", params={"slug": "recurso-indeferimento"}, headers=esc["h"], timeout=30)
        assert a.status_code == 200 and a.json()["aberto"]["q_id"] == EST["oq"]["q_id"] and a.json()["aberto"]["progresso"] == body, a.text

    def test_outro_escritorio_404(self, esc, esc2):
        base = f"{BASE}/office/cases/{esc['case_id']}/pecas/questionario"
        r = requests.post(base, json={"slug": "recurso-indeferimento", "relato": RELATO}, headers=esc2["h"], timeout=60)
        assert r.status_code == 404, r.text
        r = requests.get(f"{base}/aberto", params={"slug": "recurso-indeferimento"}, headers=esc2["h"], timeout=30)
        assert r.status_code == 404, r.text
        r = requests.post(f"{BASE}/office/cases/{esc2['case_id']}/pecas/questionario/{EST['oq']['q_id']}/avaliar", json={"respostas": {}}, headers=esc2["h"], timeout=30)
        assert r.status_code == 404, r.text
        r = requests.post(f"{BASE}/office/cases/{esc2['case_id']}/pecas/questionario/{EST['oq']['q_id']}/progresso", json={"passo": 1}, headers=esc2["h"], timeout=30)
        assert r.status_code == 404, r.text

    def test_peca_incompleta_e_completa(self, esc):
        DB.consumos.insert_one({"consumo_id": f"TEST_cs_{uuid.uuid4().hex[:8]}", "office_id": esc["office_id"], "servico": "recurso-indeferimento", "status": "debitado", "at": datetime.now(timezone.utc)})
        url = f"{BASE}/office/cases/{esc['case_id']}/pecas"
        r = requests.post(url, json={"slug": "recurso-indeferimento", "relato": RELATO, "q_id": EST["oq"]["q_id"], "respostas": {}}, headers=esc["h"], timeout=60)
        assert r.status_code == 422 and "Q-01" in r.text, r.text
        resp = _responder(EST["oq"], EST["oqdb"])
        r = requests.post(url, json={"slug": "recurso-indeferimento", "relato": RELATO, "q_id": EST["oq"]["q_id"], "respostas": resp, "observacoes": "TEST_ obs escritorio"},
                          headers=esc["h"], timeout=280)
        assert r.status_code == 200, r.text
        raw = DB.pecas.find_one({"peca_id": r.json()["peca_id"]}, {"_id": 0})
        assert "DECISÕES DO SEGURADO" in raw["fatos"] and "TEST_ obs escritorio" in raw["fatos"]
        dbq = {p["id"]: p for p in EST["oqdb"]["perguntas"]}
        escolhidos = {c for qid, oid in resp.items() if qid in dbq for o in dbq[qid]["opcoes"] if o["id"] == oid for c in o["pontos"]}
        cods = {x["codigo"] for x in raw.get("pontos") or []}
        print("office pontos:", cods, "escolhidos:", escolhidos, "tipo:", raw.get("tipo"))
        assert cods <= escolhidos, (cods, escolhidos)
        a = requests.get(f"{url}/questionario/aberto", params={"slug": "recurso-indeferimento"}, headers=esc["h"], timeout=30).json()
        assert a["aberto"] is None
