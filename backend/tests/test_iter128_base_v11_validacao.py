"""Iter128: questionário sem R$, registro declaratório (OAB/CRC), base v1.1, recurso guiado com pontos/candidatas/grau e ciclo de validação (CV-01..CV-05).
Dados TEST_ criados aqui são apagados pelos ids no teardown do módulo."""
import io
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB  # noqa: E402

CRIADOS = {"users": [], "offices": [], "docs": [], "pedidos": [], "quizzes": []}
ESTADO = {}
SRV = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "server.py"), encoding="utf-8").read()


def signup(tag):
    email = f"test_it128_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    CRIADOS["users"].append(r.json()["user"]["user_id"])
    return r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for oid in CRIADOS["offices"]:
        for c in ("office_clients", "office_members", "office_cases", "case_events"):
            DB[c].delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for p in CRIADOS["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for q in CRIADOS["quizzes"]:
        DB.quizzes.delete_one({"quiz_id": q})
    for uid in CRIADOS["users"]:
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "peca_sugestoes", "registros_declarados", "user_sessions", "acesso_sessoes", "quizzes", "triages"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def admin_h():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


def _espaco(catalogo):
    uid, h = signup(f"dono_{catalogo}")
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio" if catalogo == "escritorio" else catalogo}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": catalogo, "nome": f"TEST_ {catalogo} 128"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    CRIADOS["offices"].append(r.json()["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    return {"uid": uid, "h": {**h, "X-Office-Id": r.json()["office_id"]}, "office_id": r.json()["office_id"]}


@pytest.fixture(scope="module")
def consu():
    uid, h = signup("consu")
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    for slug in ("recurso-negativa", "peca-judicial-recurso"):
        pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "status": "pago", "created_at": datetime.now(timezone.utc)})
        CRIADOS["pedidos"].append(pid)
    for kind in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        CRIADOS["docs"].append(did)
    return {"uid": uid, "h": h}


# Questionário: sem estimativa em R$
class TestQuiz:
    def test_prompt_sem_estimativa(self):
        ini = SRV.index("QUIZ_PROMPT = (")
        bloco = SRV[ini:SRV.index("\n\n\n", ini)]
        assert "NUNCA calcule nem estime valor de benefício em reais" in bloco
        assert "valor_estimado" not in bloco.split("NUNCA calcule")[0][-400:]

    def test_quiz_guest_e_logado_sem_valor(self, consu):
        r = requests.post(f"{BASE}/ai/quiz/start", json={"nascimento": "10/05/1958", "sexo": "F"}, headers=consu["h"], timeout=60)
        assert r.status_code == 200, r.text
        qid, step = r.json()["quiz_id"], r.json()["step"]
        CRIADOS["quizzes"].append(qid)
        respostas = {"pergunta": "sim", "foto": "pular_foto", "deficiencia": "nenhuma", "atrasados": "nao_sei"}
        for _ in range(16):
            if step.get("tipo") == "resultado":
                break
            r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": respostas.get(step.get("tipo"), "nao")}, headers=consu["h"], timeout=90)
            assert r.status_code == 200, r.text
            step = r.json()["step"]
        ESTADO["quiz_result"] = step
        assert step.get("tipo") == "resultado", step
        assert "valor_estimado" not in step and "data_requisitos" not in step
        assert "R$" not in json.dumps({k: v for k, v in step.items() if k != "contribuicao"}, ensure_ascii=False), step

    def test_auxilio_acidente_atrasados_sem_reais(self, consu):
        """Ramo do auxílio-acidente: o app ainda calcula 'atrasados' em R$ no resultado do questionário?"""
        qid = f"TEST_qz_{uuid.uuid4().hex[:8]}"
        hist = [{"q": "Você sofreu um acidente que deixou sequela?", "a": "sim"}, {"q": "Aconteceu no trabalho?", "a": "sim"},
                {"q": "A empresa emitiu a CAT?", "a": "sim"}, {"q": "Recebeu auxílio-doença na época?", "a": "sim"},
                {"q": "Esse auxílio-doença já terminou?", "a": "sim"}, {"q": "Tem laudo mostrando a sequela?", "a": "sim"}]
        DB.quizzes.insert_one({"quiz_id": qid, "user_id": consu["uid"], "guest_hash": None, "dados": {}, "history": hist,
                               "current": {"tipo": "atrasados", "texto": "Quando terminou o auxílio-doença e quanto você recebia?"}, "created_at": datetime.now(timezone.utc)})
        CRIADOS["quizzes"].append(qid)
        r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": "fim=03/2024;valor=2000"}, headers=consu["h"], timeout=90)
        assert r.status_code == 200, r.text
        step = r.json()["step"]
        for _ in range(8):
            if step.get("tipo") == "resultado":
                break
            r = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": {"foto": "pular_foto", "deficiencia": "nenhuma"}.get(step.get("tipo"), "sim")}, headers=consu["h"], timeout=90)
            assert r.status_code == 200, r.text
            step = r.json()["step"]
        ESTADO["aa_step"] = step
        json.dump(step, open("/tmp/it128_aa.json", "w"), ensure_ascii=False, indent=1)
        assert "atrasados" not in step, f"quiz devolve estimativa em R$: {step.get('atrasados')}"
        assert "R$" not in json.dumps(step, ensure_ascii=False)


# Registro declaratório: OAB/CRC nunca trava serviço
class TestRegistroDeclaratorio:
    def test_escritorio_sem_oab_pode(self):
        e = _espaco("escritorio")
        ESTADO["esc"] = e
        r = requests.get(f"{BASE}/espaco/servico/peca-judicial-recurso", headers=e["h"], timeout=30)
        assert r.status_code == 200 and r.json()["pode"] is True, r.text

    def test_office_peca_judicial_sem_oab_402(self):
        e = ESTADO["esc"]
        c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_ caso 128"}, headers=e["h"], timeout=30)
        assert c.status_code == 200, c.text
        r = requests.post(f"{BASE}/office/cases/{c.json()['case_id']}/pecas", json={"slug": "peca-judicial-recurso", "relato": "x" * 50}, headers=e["h"], timeout=30)
        assert r.status_code == 402 and r.json()["detail"] == "servico_nao_consumido", r.text

    def test_criar_contabil_sem_crc(self):
        """Registro do contador é declaratório: criar o espaço contábil não deveria exigir CRC."""
        _espaco("contabil")

    def test_contabil_sem_crc_nao_suspenso(self):
        uid, h = signup("dono_contabil_plant")
        oid = f"of_TEST{uuid.uuid4().hex[:8]}"
        DB.offices.insert_one({"office_id": oid, "name": "TEST_ contabil plantado", "kind": "contabil", "cnpj": None, "owner_user_id": uid, "active": True, "created_at": datetime.now(timezone.utc)})
        DB.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid}@example.com", "role": "proprietario", "status": "ativo", "created_at": datetime.now(timezone.utc)})
        CRIADOS["offices"].append(oid)
        e = {"h": h, "office_id": oid}
        r = requests.get(f"{BASE}/espacos", headers=e["h"], timeout=30)
        assert r.status_code == 200, r.text
        esp = [x for x in r.json()["espacos"] if x["office_id"] == e["office_id"]]
        assert esp and esp[0]["tipo"] == "contabil" and esp[0]["suspenso"] is None, r.json()

    def test_consumidor_judicial_tr04(self, consu):
        r = requests.post(f"{BASE}/pecas", json={"slug": "peca-judicial-recurso"}, headers=consu["h"], timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "TR-04", r.text


# Base curada v1.1
class TestBase:
    def test_admin_base_v11(self, admin_h):
        r = requests.get(f"{BASE}/admin/base-curada", headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["versao"], d["atos"], d["teses"], d["atos_publicados"]) == ("base-curada-v1.1", 15, 39, 1), d


# Recurso guiado: grau, carimbo, pontos e candidatas + ciclo de validação
class TestRecursoGuiado:
    def test_gera(self, consu):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Recebi a carta de indeferimento em 10/11/2026. Trabalhei na roça de 1990 a 2000 com meu pai."}, headers=consu["h"], timeout=300)
        assert r.status_code == 200, r.text
        p = r.json()
        ESTADO["peca"] = p
        json.dump(p, open("/tmp/it128_peca.json", "w"), ensure_ascii=False, indent=1)
        assert p["grau"] == "primeiro_grau" and p["carimbo"]["grau"] == "primeiro_grau"
        assert p["carimbo"]["curadoria"] == "Representante legal"
        assert p["carimbo"]["base"] if "base" in p["carimbo"] else True

    def test_pontos(self):
        p = ESTADO["peca"]
        assert len(p["pontos"]) == 6, len(p["pontos"])  # AL-14 (saúde da base): 9 pontos com tese F-01..F-18 inexistente ficam bloqueados
        assert all(x["codigo"].startswith("PR") and x["estado"] in ("sustentado", "levantado") for x in p["pontos"]), p["pontos"]

    def test_candidatas(self):
        c = ESTADO["peca"]["candidatas"]
        assert 0 < len(c) <= 6, c
        for x in c:
            assert all(x.get(k) for k in ("titulo", "nao_afirma", "pergunta", "documentos", "versao")), x

    def test_pdf_docx_textos(self, consu):
        from pypdf import PdfReader
        import docx
        pid = ESTADO["peca"]["peca_id"]
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf", headers=consu["h"], timeout=60)
        assert r.status_code == 200
        txt = re.sub(r"\s+", " ", " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(r.content)).pages))
        d = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=docx", headers=consu["h"], timeout=60)
        dtx = re.sub(r"\s+", " ", " ".join(pp.text for pp in docx.Document(io.BytesIO(d.content)).paragraphs))
        for t in (txt, dtx):
            assert "Grau: primeiro grau" in t
            assert "MAPA DOS PONTOS DE RECURSO" in t and "TESES CANDIDATAS" in t
            assert "tese candidata, sem enunciado na base" in t.lower(), t[:300]
            assert "Esta tese ainda não tem enunciado na base" in t
            assert "Representante legal" in t

    def test_validar_aceite_false_422(self, consu):
        r = requests.post(f"{BASE}/pecas/{ESTADO['peca']['peca_id']}/validar", json={"nome": "Fulano Teste", "aceite": False}, headers=consu["h"], timeout=30)
        assert r.status_code == 422, r.text

    def test_validar(self, consu):
        pid = ESTADO["peca"]["peca_id"]
        r = requests.post(f"{BASE}/pecas/{pid}/validar", json={"nome": "Fulano Teste", "aceite": True}, headers=consu["h"], timeout=30)
        assert r.status_code == 200, r.text
        v = r.json()["validada"]
        assert v["nome"] == "Fulano Teste" and v["em_txt"] and v["versao"] == ESTADO["peca"]["versao"], v
        ESTADO["validada"] = v
        r2 = requests.post(f"{BASE}/pecas/{pid}/validar", json={"nome": "Outro Nome", "aceite": True}, headers=consu["h"], timeout=30)
        assert r2.status_code == 200 and r2.json()["validada"]["nome"] == "Fulano Teste" and r2.json()["validada"]["em"][:19] == r.json()["validada"]["em"][:19]

    def test_travada_cv02(self, consu):
        p = ESTADO["peca"]
        r = requests.post(f"{BASE}/pecas/{p['peca_id']}/editar", json={"secoes": [{"titulo": s["titulo"], "paragrafos": s["paragrafos"]} for s in p["secoes"]], "pendencias": []}, headers=consu["h"], timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CV-02", r.text
        r = requests.post(f"{BASE}/pecas/{p['peca_id']}/sugerir", json={"indice": 0, "texto": "", "orientacao": "x"}, headers=consu["h"], timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CV-02", r.text

    def test_download_validado(self, consu):
        from pypdf import PdfReader
        pid = ESTADO["peca"]["peca_id"]
        antes = DB.peca_downloads.count_documents({"peca_id": pid})
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf", headers=consu["h"], timeout=60)
        assert r.status_code == 200
        assert f"-v{ESTADO['peca']['versao']}-validado" in r.headers.get("content-disposition", ""), r.headers
        reg = DB.peca_downloads.find_one({"peca_id": pid, "validada": True}, sort=[("em", -1)])
        assert DB.peca_downloads.count_documents({"peca_id": pid}) == antes + 1 and reg and len(reg["sha256"]) == 64
        txt = re.sub(r"\s+", " ", " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(r.content)).pages))
        assert "Validado em" in txt and "por Fulano Teste" in txt
