"""Iter131: questionário de decisão (IA real), avaliação das escolhas, peça do cliente sem teses/códigos internos,
PDF/DOCX do cliente, e reteste iter130 (versão 2º grau=1, GR-03, GR-01 admin, divergências bloqueantes primeiro).
Limpa só os ids criados aqui."""
import io
import json
import re
import sys
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

CODE = re.compile(r"\b(PR|CF|BE|PAR|D|AL|GR)-\d{2}\b")
FORA = {"BE-09", "BE-10", "BE-23", "BE-24"}
ETAPAS = ["Seus dados e o benefício", "Ato recorrido e data da ciência", "Tempestividade", "Dos fatos", "Do pedido de reforma", "Dos documentos que instruem"]
CRIADOS = {"users": [], "docs": [], "pedidos": []}
EST = {}


def _doc(uid, kind):
    did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
    DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
    CRIADOS["docs"].append(did)


def _pedido(uid, grau=None):
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "centavos": 1, "nome": "TEST_",
                                   "created_at": datetime.now(timezone.utc), **({"grau": grau} if grau else {})})
    CRIADOS["pedidos"].append(pid)


def _novo(tag, admin=False):
    email = f"test_it131{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ It131 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    if admin:
        DB.users.update_one({"user_id": uid}, {"$set": {"role": "admin"}})
    return {"h": h, "uid": uid, "email": email}


@pytest.fixture(scope="module")
def cli():
    c = _novo("c")
    yield c
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for p in CRIADOS["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for u in CRIADOS["users"]:
        DB.servico_pedidos.delete_many({"user_id": u})
        for pid in DB.pecas.distinct("peca_id", {"user_id": u}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for col in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_questionarios", "peca_sugestoes"):
            DB[col].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})


@pytest.fixture(scope="module")
def adm():
    return _novo("a", admin=True)


def _sem_codigos(obj, onde):
    s = json.dumps(obj, ensure_ascii=False)
    m = CODE.findall(s)
    assert not CODE.search(s), f"{onde}: códigos internos {CODE.search(s).group(0)} em {s[:300]}"


# --- Questionário
class TestQuestionario:
    def test_sem_docs_g2(self, adm):
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa"}, headers=adm["h"], timeout=60)
        assert r.status_code == 422, r.text
        assert "G2" in r.text, r.text

    def test_slug_sem_questionario(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "inexistente-x"}, headers=cli["h"], timeout=30)
        assert r.status_code == 422, r.text

    def test_gera(self, cli):
        _pedido(cli["uid"])
        for k in ("cnis", "carta_inss"):
            _doc(cli["uid"], k)
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."},
                          headers=cli["h"], timeout=200)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["q"] = d
        assert d["q_id"].startswith("pq_") and d["etapas"] == ETAPAS
        pg = d["perguntas"]
        assert 3 <= len(pg) <= 15, len(pg)
        idx = [ETAPAS.index(q["etapa"]) for q in pg]
        assert idx == sorted(idx), idx
        for q in pg:
            assert set(q) >= {"id", "etapa", "tipo", "texto", "porque", "opcoes"}
            assert q["tipo"] in ("escolha", "texto")
            if q["tipo"] == "escolha":
                assert any(o["texto"] == "Não sei ou prefiro não incluir" or "não sei" in o["texto"].lower() for o in q["opcoes"]), q
                assert all(set(o) == {"id", "texto"} for o in q["opcoes"]), q
            else:
                assert q["opcoes"] == []
        _sem_codigos(pg, "perguntas")
        print("ETAPAS:", [(q["id"], q["etapa"], q["tipo"]) for q in pg])

    def test_db_internos(self):
        q = DB.peca_questionarios.find_one({"q_id": EST["q"]["q_id"]}, {"_id": 0})
        assert q
        ops = [o for p in q["perguntas"] for o in p["opcoes"]]
        assert all("pontos" in o and "teses" in o for o in ops)
        teses = {t for o in ops for t in o["teses"]}
        assert not teses & FORA, teses
        EST["db_q"] = q
        print("pontos internos:", {c for o in ops for c in o["pontos"]}, "teses:", teses)

    def test_avaliar_vazio(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/avaliar", json={"respostas": {}}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["completo"] is False and d["escolhas"] == []
        assert len([a for a in d["avisos"] if a.startswith("Responda: ")]) == len(EST["q"]["perguntas"])

    def test_avaliar_outro_usuario_404(self, adm):
        r = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/avaliar", json={"respostas": {}}, headers=adm["h"], timeout=30)
        assert r.status_code == 404, r.text

    def test_peca_incompleta_q01(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "q_id": EST["q"]["q_id"], "respostas": {}}, headers=cli["h"], timeout=60)
        assert r.status_code == 422 and "Q-01" in r.text, r.text

    def test_avaliar_completo(self, cli):
        resp, notas = {}, {}
        dbq = {p["id"]: p for p in EST["db_q"]["perguntas"]}
        for q in EST["q"]["perguntas"]:
            if q["tipo"] == "texto":
                resp[q["id"]] = "TEST_ 10/11/2026"
            else:  # prefere uma opção que aciona ponto interno
                ops = dbq[q["id"]]["opcoes"]
                o = next((x for x in ops if x["pontos"]), ops[0])
                resp[q["id"]] = o["id"]
        notas[EST["q"]["perguntas"][0]["id"]] = "TEST_ minha observação"
        r = requests.post(f"{BASE}/pecas/questionario/{EST['q']['q_id']}/avaliar", json={"respostas": resp, "notas": notas}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["resp"], EST["notas"], EST["av"] = resp, notas, d
        assert d["completo"] is True, d
        assert all(set(e) >= {"etapa", "pergunta", "resposta", "nota"} for e in d["escolhas"])
        assert d["escolhas"][0]["nota"] == "TEST_ minha observação"
        assert not any(a.startswith("Responda") for a in d["avisos"])
        assert not any(re.search(r"\bD-\d+", a) for a in d["avisos"]), d["avisos"]
        assert "pontos" not in d and "teses" not in d
        _sem_codigos(d, "avaliar")
        print("avisos:", d["avisos"])

    def test_peca_com_escolhas(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "q_id": EST["q"]["q_id"], "respostas": EST["resp"], "notas": EST["notas"],
                                                 "observacoes": "TEST_ Quero acrescentar que trabalhei também como diarista em 2006."}, headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        p = r.json()
        EST["peca"] = p
        for k in ("candidatas", "teses_usadas", "lacunas", "fatos"):
            assert k not in p, k
        assert all(set(s) == {"titulo", "paragrafos"} for s in p["secoes"])
        assert all(re.fullmatch(r"p\d+", x["codigo"]) for x in p["pontos"])
        assert set(p["carimbo"]) == {"motor", "base", "gerado_em", "responsavel", "curadoria"}, p["carimbo"]
        dr = [s for s in p["secoes"] if "direito" in s["titulo"].lower()]
        assert not any("(PAR-" in t for s in dr for t in s["paragrafos"])
        _sem_codigos({k: v for k, v in p.items() if k not in ("peca_id", "user_id")}, "peça cliente")

    def test_peca_so_pontos_escolhidos(self, cli):
        raw = DB.pecas.find_one({"peca_id": EST["peca"]["peca_id"]}, {"_id": 0})
        EST["raw"] = raw
        dbq = {p["id"]: p for p in EST["db_q"]["perguntas"]}
        escolhidos = {c for qid, oid in EST["resp"].items() for o in dbq[qid]["opcoes"] if o["id"] == oid for c in o["pontos"]}
        cods = {x["codigo"] for x in raw.get("pontos") or []}
        assert cods <= escolhidos, (cods, escolhidos)
        assert "DECISÕES DO SEGURADO" in raw["fatos"] and "OBSERVAÇÕES E ADIÇÕES DO SEGURADO" in raw["fatos"]
        assert "TEST_ minha observação" in raw["fatos"]

    def test_get_pecas(self, cli):
        r = requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30)
        assert r.status_code == 200
        p = next(x for x in r.json() if x["peca_id"] == EST["peca"]["peca_id"])
        for k in ("candidatas", "teses_usadas", "lacunas", "fatos"):
            assert k not in p
        _sem_codigos({k: v for k, v in p.items() if k not in ("peca_id", "user_id")}, "GET /pecas")

    def test_pdf_docx_cliente(self, cli):
        from docx import Document
        r = requests.get(f"{BASE}/pecas/{EST['peca']['peca_id']}/arquivo", params={"formato": "docx"}, headers=cli["h"], timeout=60)
        assert r.status_code == 200
        txt = "\n".join(p.text for p in Document(io.BytesIO(r.content)).paragraphs)
        assert "MAPA DOS PONTOS" not in txt and "TESES CANDIDATAS" not in txt and "teses:" not in txt
        assert "Ressalva" in txt
        if any(x["estado"] != "sustentado" for x in EST["raw"].get("pontos") or []):
            assert "DOCUMENTOS QUE AINDA FORTALECEM O RECURSO" in txt
        assert not CODE.search(txt), CODE.search(txt).group(0)
        r2 = requests.get(f"{BASE}/pecas/{EST['peca']['peca_id']}/arquivo", params={"formato": "pdf"}, headers=cli["h"], timeout=60)
        assert r2.status_code == 200 and r2.content[:4] == b"%PDF"
        from pypdf import PdfReader
        pt = "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(r2.content)).pages)
        assert "MAPA DOS PONTOS" not in pt and "TESES CANDIDATAS" not in pt and "teses:" not in pt
        assert "Ressalva" in pt

    def test_interno_mantem_tudo(self):
        import importlib
        sys.path.insert(0, "/app/backend")
        pc = importlib.import_module("pecas")
        raw = dict(EST["raw"])
        raw["candidatas"] = raw.get("candidatas") or [{"codigo": "BE-01", "titulo": "x", "versao": "1", "nao_afirma": "y", "ficha": "APROVADA"}]
        txt = "\n".join(pc.paragrafos(raw, True))
        if raw.get("pontos"):
            assert "MAPA DOS PONTOS" in txt
        assert "TESES CANDIDATAS" in txt and "teses:" in txt


# --- Reteste iter130
class TestReteste130:
    def test_admin_gr01(self, adm):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau"}, headers=adm["h"], timeout=60)
        assert r.status_code == 422 and "GR-01" in r.text, r.text

    def test_gr03(self, cli):
        _doc(cli["uid"], "decisao_junta")
        _pedido(cli["uid"], "segundo_grau")
        r = requests.post(f"{BASE}/servicos/recurso-negativa/pedido", json={"forma": "PIX", "grau": "segundo_grau"}, headers=cli["h"], timeout=30)
        assert r.status_code == 409 and "GR-03" in r.text, r.text

    def test_versao_segundo_grau(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau"}, headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["grau"] == "segundo_grau" and p["versao"] == 1, (p.get("grau"), p.get("versao"))
        assert all(not re.search(r"\bD-\d+", x.get("documento") or "") for x in p["pontos"])

    def test_divergencias_ordem(self):
        h = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30).json()["session_token"]
        r = requests.get(f"{BASE}/admin/base-curada/saude", headers={"Authorization": f"Bearer {h}"}, timeout=60)
        assert r.status_code == 200
        sev = [d.get("severidade") for d in r.json().get("divergencias") or []]
        if "bloqueante" in [s.lower() for s in sev if s] and "alerta" in [s.lower() for s in sev if s]:
            low = [s.lower() for s in sev]
            assert max(i for i, s in enumerate(low) if s == "bloqueante") < min(i for i, s in enumerate(low) if s == "alerta"), sev
        print("sev:", sev[:10])
