"""Iter133: recurso sempre fundamentado (sem 'degradado'/'sem fundamentação' para o cliente), aviso de observação contra tese reprovada,
questionário do escritório com etapas do tipo (judicial/defesa) e limite 30/dia. IA real. Limpa só os ids criados aqui."""
import io
import json
import re
import sys
import os
import uuid
import zipfile
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

CODE = re.compile(r"\b(PR|CF|BE|PAR|D|AL|GR)-\d{2}\b")
LEI = re.compile(r"\bLei\s*(n[º°o.]*\s*)?\d|\bart(\.|igo)\s*\d|\bs[úu]mula\s*(n[º°o.]*\s*)?\d|\b\d{1,2}\.\d{3}/\d{2,4}\b|\bTema\s*\d", re.I)
SEM = re.compile(r"sem fundamenta|n[ãa]o protocolar", re.I)
CRIADOS = {"users": [], "docs": [], "pedidos": [], "offices": []}
EST = {}
RELATO = "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."
RELATO_JUD = "TEST_ Cliente teve aposentadoria por idade negada pelo INSS em 2026 e o recurso administrativo foi mantido pela Junta. Quer entrar na Justiça Federal."
RELATO_DEF = "TEST_ A empresa recebeu auto de infração da Receita sobre contribuição previdenciária de 2024, notificada em 01/11/2026, prazo de 30 dias."


def _novo(tag):
    email = f"test_it133{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ It133 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    CRIADOS["users"].append(r.json()["user"]["user_id"])
    return {"h": {"Authorization": f"Bearer {r.json()['session_token']}"}, "uid": r.json()["user"]["user_id"]}


def _escritorio(tag, catalogo):
    d = _novo(tag)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": catalogo}, headers=d["h"], timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": catalogo, "nome": f"TEST_ Espaco 133 {tag}"}, headers=d["h"], timeout=30)
    assert r.status_code == 200, r.text
    d["office_id"] = r.json()["office_id"]
    CRIADOS["offices"].append(d["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=d["h"], timeout=30)
    c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_ caso 133"}, headers=d["h"], timeout=30)
    assert c.status_code == 200, c.text
    d["case_id"] = c.json()["case_id"]
    return d


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for oid in CRIADOS["offices"]:
        for c in ("office_clients", "office_members", "office_cases", "case_events", "peca_questionarios", "consumos"):
            DB[c].delete_many({"office_id": oid})
        DB.pecas.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for u in CRIADOS["users"]:
        DB.servico_pedidos.delete_many({"user_id": u})
        for pid in DB.pecas.distinct("peca_id", {"user_id": u}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for col in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_questionarios", "peca_sugestoes"):
            DB[col].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})


@pytest.fixture(scope="module")
def cli():
    c = _novo("c")
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=c["h"], timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=c["h"], timeout=30)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_pd_{uuid.uuid4().hex[:8]}", "user_id": c["uid"], "slug": "recurso-negativa", "status": "pago",
                                   "centavos": 1, "nome": "TEST_", "created_at": datetime.now(timezone.utc)})
    for k in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": c["uid"], "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        CRIADOS["docs"].append(did)
    return c


# --- Cliente: questionário -> avaliar (observação contra tese reprovada) -> peça sempre fundamentada
class TestCliente:
    def test_questionario(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": RELATO}, headers=cli["h"], timeout=200)
        assert r.status_code == 200, r.text
        EST["q"] = r.json()
        assert 2 <= len(EST["q"]["perguntas"]) <= 15

    def _resp(self):
        return {q["id"]: ("TEST_ 10/11/2026" if q["tipo"] == "texto" else q["opcoes"][0]["id"]) for q in EST["q"]["perguntas"]}

    def test_avaliar_reprovadas(self, cli):
        q = EST["q"]
        r = requests.post(f"{BASE}/pecas/questionario/{q['q_id']}/avaliar", json={"respostas": self._resp(), "notas": {q["perguntas"][0]["id"]: "quero pedir a revisão da vida toda"},
                                                                                "observacoes": "também a desaposentação"}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        av = r.json()["avisos"]
        print("avisos:", av)
        assert any(a.startswith("Sua observação fala de “Revisão da vida toda”. Esse caminho não será usado") for a in av)
        assert any("Desaposentação" in a and "não será usado" in a for a in av)
        assert r.json()["completo"] is True

    def test_avaliar_observacao_comum(self, cli):
        q = EST["q"]
        r = requests.post(f"{BASE}/pecas/questionario/{q['q_id']}/avaliar", json={"respostas": self._resp(), "notas": {q["perguntas"][0]["id"]: "trabalhei na roça"},
                                                                                "observacoes": "trabalhei na roça"}, headers=cli["h"], timeout=30)
        assert r.status_code == 200
        assert not any("não será usado" in a for a in r.json()["avisos"])

    def test_peca_fundamentada(self, cli):
        q = EST["q"]
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": RELATO, "q_id": q["q_id"], "respostas": self._resp(),
                                                 "notas": {}, "observacoes": "TEST_ trabalhei na roça com meu pai"}, headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        p = EST["p"] = r.json()
        s = json.dumps(p, ensure_ascii=False)
        print("titulo:", p["titulo"])
        direito = next(x for x in p["secoes"] if x["titulo"].lower() == "do direito")
        print("DO DIREITO:", direito["paragrafos"])
        raw = DB.pecas.find_one({"peca_id": p["peca_id"]}, {"_id": 0})
        print("degradado(raw):", raw.get("degradado"), "resposta:", p.get("resposta"))
        assert "degradado" not in p
        assert not p["titulo"].startswith("Relatório de fatos e lacunas")
        assert not SEM.search(s), SEM.search(s)
        assert not CODE.search(s), CODE.search(s).group(0)
        assert not LEI.search("\n".join(y for x in p["secoes"] for y in x["paragrafos"])), LEI.search(s)
        assert any("[A PREENCHER: fundamentação" not in t for t in direito["paragrafos"]), "Do direito sem fundamentação"

    def test_resposta_nao_diz_base_nao_cobre(self, cli):
        assert "não cobre" not in (EST["p"].get("resposta") or ""), EST["p"].get("resposta")

    def test_arquivos_sem_faixa(self, cli):
        pid = EST["p"]["peca_id"]
        # iter134: recurso guiado só baixa depois de emitido (CV-06)
        requests.post(f"{BASE}/pecas/{pid}/validar", json={"nome": "TEST_ Cliente", "aceite": True}, headers=cli["h"], timeout=30)
        d = requests.get(f"{BASE}/pecas/{pid}/arquivo", params={"formato": "docx"}, headers=cli["h"], timeout=60)
        assert d.status_code == 200, d.text
        xml = "".join(zipfile.ZipFile(io.BytesIO(d.content)).read(n).decode("utf-8", "ignore") for n in zipfile.ZipFile(io.BytesIO(d.content)).namelist() if n.endswith(".xml"))
        assert "SEM FUNDAMENTAÇÃO" not in xml and "NÃO PROTOCOLAR" not in xml
        assert "Documento de apoio" in xml
        assert not CODE.search(re.sub(r"<[^>]+>", "", xml))
        f = requests.get(f"{BASE}/pecas/{pid}/arquivo", params={"formato": "pdf"}, headers=cli["h"], timeout=60)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
        try:
            from pypdf import PdfReader
            txt = "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(f.content)).pages)
            assert "SEM FUNDAMENTA" not in txt.upper()
            assert "Documento de apoio" in txt
        except ImportError:
            pass


# --- Escritório/contábil: questionário com etapas do tipo da peça
class TestEscritorioEtapas:
    def test_judicial(self):
        e = _escritorio("j", "escritorio")
        r = requests.post(f"{BASE}/office/cases/{e['case_id']}/pecas/questionario", json={"slug": "peca-judicial-recurso", "relato": RELATO_JUD}, headers=e["h"], timeout=200)
        assert r.status_code == 200, r.text
        et = r.json()["etapas"]
        print("judicial etapas:", et, [q["etapa"] for q in r.json()["perguntas"]])
        assert et == ["Endereçamento", "Qualificação das partes", "Síntese do ato impugnado", "Dos fatos", "Dos pedidos", "Das provas"]
        assert all(q["etapa"] in et for q in r.json()["perguntas"])
        assert not CODE.search(json.dumps(r.json(), ensure_ascii=False))

    def test_defesa_contabil(self):
        e = _escritorio("d", "contabil")
        r = requests.post(f"{BASE}/office/cases/{e['case_id']}/pecas/questionario", json={"slug": "tese-defensiva-auto", "relato": RELATO_DEF}, headers=e["h"], timeout=200)
        assert r.status_code == 200, r.text
        et = r.json()["etapas"]
        print("defesa etapas:", et)
        assert "Identificação do auto" in et and "Do mérito" not in et and "Das preliminares" not in et

    def test_limite_30(self):
        e = _escritorio("l", "escritorio")
        DB.peca_questionarios.insert_many([{"q_id": f"TEST_pq_{uuid.uuid4().hex[:8]}", "office_id": e["office_id"], "case_id": e["case_id"], "slug": "recurso-indeferimento",
                                            "grau": "primeiro_grau", "perguntas": [], "at": datetime.now(timezone.utc), "concluido": True} for _ in range(30)])
        r = requests.post(f"{BASE}/office/cases/{e['case_id']}/pecas/questionario", json={"slug": "recurso-indeferimento", "relato": RELATO}, headers=e["h"], timeout=60)
        assert r.status_code == 429, r.text
