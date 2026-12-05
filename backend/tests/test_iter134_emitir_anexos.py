"""Iter134: recurso guiado do cliente — documento inteiro, lista de anexos, emitir trava edição (CV-02), download só depois de emitir (CV-06),
PDF/DOCX com 'DOCUMENTOS PARA ANEXAR AO RECURSO'; aviso de tese reprovada sem falso positivo. IA real. Limpa só os ids criados aqui."""
import io
import os
import sys
import uuid
import zipfile
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

CRIADOS = {"users": [], "docs": []}
EST = {}
RELATO = "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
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
    email = f"test_it134c_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It134 Cliente", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_pd_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": "recurso-negativa", "status": "pago",
                                   "centavos": 1, "nome": "TEST_", "created_at": datetime.now(timezone.utc)})
    for k in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        CRIADOS["docs"].append(did)
    return {"h": h, "uid": uid}


def _resp():
    return {q["id"]: ("TEST_ 10/11/2026" if q["tipo"] == "texto" else q["opcoes"][0]["id"]) for q in EST["q"]["perguntas"]}


# --- questionário e aviso de tese reprovada (sem falso positivo)
class TestReprovadas:
    def test_questionario(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": RELATO}, headers=cli["h"], timeout=200)
        assert r.status_code == 200, r.text
        EST["q"] = r.json()
        assert len(EST["q"]["perguntas"]) >= 2

    def _av(self, cli, nota):
        q = EST["q"]
        r = requests.post(f"{BASE}/pecas/questionario/{q['q_id']}/avaliar", json={"respostas": _resp(), "notas": {q["perguntas"][0]["id"]: nota}, "observacoes": nota},
                          headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        return r.json()["avisos"]

    def test_vida_toda_na_roca_sem_aviso(self, cli):
        av = self._av(cli, "trabalhei a vida toda na roça")
        print("roça:", av)
        assert not any("não será usado" in a for a in av), av

    def test_minhas_contribuicoes_sem_aviso(self, cli):
        av = self._av(cli, "paguei minhas contribuições como contribuinte individual e tenho aposentadoria especial negada")
        print("contribuições:", av)
        assert not any("não será usado" in a for a in av), av

    def test_palavra_aposentadoria_sem_aviso(self, cli):
        # 'aposentadoria' (13 letras) entra como frase isolada em contra_reprovadas e casa com qualquer tese 'Aposentadoria ...'
        av = self._av(cli, "minha aposentadoria por idade foi negada")
        print("aposentadoria:", av)
        assert not any("não será usado" in a for a in av), av

    def test_revisao_vida_toda_com_aviso(self, cli):
        av = self._av(cli, "quero a revisão da vida toda")
        print("rvt:", av)
        assert any("Revisão da vida toda" in a and "não será usado" in a for a in av), av


# --- emitir: lê inteiro, anexos, trava e libera download
class TestEmitir:
    def test_gera_peca(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": RELATO, "q_id": EST["q"]["q_id"], "respostas": _resp(), "notas": {},
                                                 "observacoes": "TEST_ trabalhei na roça com meu pai"}, headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        EST["p"] = r.json()
        assert EST["p"]["tipo"] == "recurso_guiado" and not EST["p"].get("validada")

    def test_lista_tem_anexos(self, cli):
        r = requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30)
        assert r.status_code == 200
        p = next(x for x in r.json() if x["peca_id"] == EST["p"]["peca_id"])
        an = p["anexos"]
        print("anexos:", an)
        assert an[0] == {"documento": "Este recurso, em PDF", "falta": False}
        docs = [a["documento"] for a in an]
        assert any("identidade" in d.lower() for d in docs) and any("Carta" in d for d in docs) and any("CNIS" in d for d in docs)
        assert all(isinstance(a["falta"], bool) for a in an)
        assert all(len(x["paragrafos"]) >= 1 for x in p["secoes"])

    @pytest.mark.parametrize("fmt", ["pdf", "docx"])
    def test_arquivo_antes_de_emitir_409(self, cli, fmt):
        r = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": fmt}, headers=cli["h"], timeout=60)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "CV-06"

    def test_validar_sem_aceite_422(self, cli):
        r = requests.post(f"{BASE}/pecas/{EST['p']['peca_id']}/validar", json={"nome": "TEST_ Cliente", "aceite": False}, headers=cli["h"], timeout=30)
        assert r.status_code == 422

    def test_emitir(self, cli):
        r = requests.post(f"{BASE}/pecas/{EST['p']['peca_id']}/validar", json={"nome": "TEST_ Cliente", "aceite": True}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        v = r.json()["validada"]
        assert v["nome"] == "TEST_ Cliente" and v["em_txt"]
        g = next(x for x in requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30).json() if x["peca_id"] == EST["p"]["peca_id"])
        assert g["validada"]["versao"] == EST["p"]["versao"]

    def test_editar_travado(self, cli):
        p = EST["p"]
        r = requests.post(f"{BASE}/pecas/{p['peca_id']}/editar", json={"secoes": p["secoes"]}, headers=cli["h"], timeout=30)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "CV-02"

    def test_sugerir_travado(self, cli):
        r = requests.post(f"{BASE}/pecas/{EST['p']['peca_id']}/sugerir", json={"indice": 0, "orientacao": "TEST_ melhore", "texto": ""}, headers=cli["h"], timeout=30)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "CV-02"

    def test_docx_com_anexos(self, cli):
        d = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": "docx"}, headers=cli["h"], timeout=60)
        assert d.status_code == 200, d.text
        z = zipfile.ZipFile(io.BytesIO(d.content))
        xml = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
        assert "DOCUMENTOS PARA ANEXAR AO RECURSO" in xml and "Este recurso, em PDF" in xml

    def test_pdf_com_anexos(self, cli):
        f = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": "pdf"}, headers=cli["h"], timeout=60)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
        from pypdf import PdfReader
        txt = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(f.content)).pages)
        assert "DOCUMENTOS PARA ANEXAR AO RECURSO" in " ".join(txt.split())

    def test_token_query_download(self, cli):
        tok = cli["h"]["Authorization"].split()[1]
        f = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": "pdf", "token": tok}, timeout=60)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
