"""Iter129: reteste — questionário auxílio-acidente sem R$ (só mês/ano) e CRC declaratório/opcional no POST /espacos.
Dados TEST_ criados aqui são apagados pelos ids no teardown do módulo."""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB  # noqa: E402

CRIADOS = {"users": [], "offices": [], "quizzes": []}
SRV = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "server.py"), encoding="utf-8").read()


def signup(tag):
    email = f"test_it129_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    CRIADOS["users"].append(r.json()["user"]["user_id"])
    return r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for oid in CRIADOS["offices"]:
        for c in ("office_clients", "office_members", "office_cases", "case_events", "cobrancas", "office_wallet"):
            DB[c].delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for q in CRIADOS["quizzes"]:
        DB.quizzes.delete_one({"quiz_id": q})
    for uid in CRIADOS["users"]:
        for c in ("registros_declarados", "user_sessions", "acesso_sessoes", "quizzes", "triages", "drive_analyses"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# Questionário auxílio-acidente: passo 'atrasados' só com mês/ano, sem R$
class TestQuizAtrasados:
    def test_prompt_atrasados_sem_valor(self):
        ini = SRV.index("QUIZ_PROMPT = (")
        bloco = SRV[ini:SRV.index("\n\n\n", ini)]
        assert "sem valor e sem cálculo" in bloco
        assert "Quanto recebia" not in bloco and "valor=" not in bloco

    def test_pdf_sem_atrasados_estimados(self):
        assert "Atrasados estimados" not in SRV
        assert "use estes números" not in SRV

    def test_aa_resultado_sem_reais(self):
        uid, h = signup("consu")
        requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
        qid = f"TEST_qz_{uuid.uuid4().hex[:8]}"
        hist = [{"q": "Você sofreu um acidente que deixou sequela?", "a": "sim"}, {"q": "Aconteceu no trabalho?", "a": "sim"},
                {"q": "A empresa emitiu a CAT?", "a": "sim"}, {"q": "Recebeu auxílio-doença na época?", "a": "sim"},
                {"q": "Esse auxílio-doença já terminou?", "a": "sim"}, {"q": "Tem laudo mostrando a sequela?", "a": "sim"}]
        DB.quizzes.insert_one({"quiz_id": qid, "user_id": uid, "guest_hash": None, "dados": {}, "history": hist,
                               "current": {"tipo": "atrasados", "texto": "Em que mês e ano terminou o auxílio-doença?"}, "created_at": datetime.now(timezone.utc)})
        CRIADOS["quizzes"].append(qid)
        r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": "fim=03/2024"}, headers=h, timeout=90)
        assert r.status_code == 200, r.text
        step = r.json()["step"]
        for _ in range(8):
            if step.get("tipo") == "resultado":
                break
            r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": {"foto": "pular_foto", "deficiencia": "nenhuma", "atrasados": "fim=03/2024"}.get(step.get("tipo"), "sim")}, headers=h, timeout=90)
            assert r.status_code == 200, r.text
            step = r.json()["step"]
        json.dump(step, open("/tmp/it129_aa.json", "w"), ensure_ascii=False, indent=1)
        assert step.get("tipo") == "resultado", step
        assert "atrasados" not in step, step.get("atrasados")
        assert "R$" not in json.dumps(step, ensure_ascii=False), step
        qz = DB.quizzes.find_one({"quiz_id": qid}, {"_id": 0, "history": 1})
        hist_txt = json.dumps(qz["history"], ensure_ascii=False)
        assert "use estes números" not in hist_txt and "R$" not in hist_txt, hist_txt
        assert "terminou em 03/2024" in hist_txt and "sem valor calculado" in hist_txt, hist_txt

    def test_aa_resposta_legada_com_valor_ignorada(self):
        """Cliente antigo que ainda manda 'valor=' não gera cálculo."""
        uid, h = signup("consu2")
        qid = f"TEST_qz_{uuid.uuid4().hex[:8]}"
        DB.quizzes.insert_one({"quiz_id": qid, "user_id": uid, "guest_hash": None, "dados": {}, "history": [{"q": "Você sofreu um acidente que deixou sequela?", "a": "sim"}],
                               "current": {"tipo": "atrasados", "texto": "Em que mês e ano terminou o auxílio-doença?"}, "created_at": datetime.now(timezone.utc)})
        CRIADOS["quizzes"].append(qid)
        r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": "fim=03/2024;valor=2000"}, headers=h, timeout=90)
        assert r.status_code == 200, r.text
        assert "atrasados" not in r.json()["step"] or r.json()["step"].get("tipo") == "atrasados"
        qz = DB.quizzes.find_one({"quiz_id": qid}, {"_id": 0, "history": 1})
        assert "2000" not in qz["history"][-1]["a"] and "R$" not in qz["history"][-1]["a"], qz["history"][-1]


# POST /espacos contábil: CRC declaratório e opcional
class TestEspacoContabil:
    def _criar(self, payload):
        uid, h = signup("dono_cont")
        requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=h, timeout=30)
        r = requests.post(f"{BASE}/espacos", json=payload, headers=h, timeout=30)
        if r.status_code == 200:
            CRIADOS["offices"].append(r.json()["office_id"])
        return uid, h, r

    def test_sem_registro_200(self):
        uid, h, r = self._criar({"catalogo": "contabil", "nome": "TEST_ Contabil 129"})
        assert r.status_code == 200, r.text
        assert r.json()["kind"] == "contabil"
        esp = [x for x in requests.get(f"{BASE}/espacos", headers=h, timeout=30).json()["espacos"] if x["office_id"] == r.json()["office_id"]]
        assert esp and esp[0]["tipo"] == "contabil" and esp[0]["suspenso"] is None, esp
        assert DB.registros_declarados.count_documents({"user_id": uid}) == 0

    def test_registro_aceite_false_422(self):
        uid, h, r = self._criar({"catalogo": "contabil", "nome": "TEST_ Contabil 129b", "registro": {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": False}})
        assert r.status_code == 422 and r.json()["detail"] == "aceite_obrigatorio", r.text
        assert DB.offices.count_documents({"owner_user_id": uid}) == 0

    def test_registro_aceite_true_200(self):
        uid, h, r = self._criar({"catalogo": "contabil", "nome": "TEST_ Contabil 129c", "registro": {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": True}})
        assert r.status_code == 200, r.text
        reg = DB.registros_declarados.find_one({"user_id": uid, "tipo": "CRC", "ativo": True}, {"_id": 0})
        assert reg and reg["estado"] == "declarado", reg
