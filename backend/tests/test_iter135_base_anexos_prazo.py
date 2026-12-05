"""Iter135: base curada (BE-09/BE-10 aceitas, LC 142/2013), lista de anexos com falta real (identidade/carta/CNIS), CNIS enviado deixa de faltar,
PDF/DOCX com '(ainda falta enviar)', prazo do recurso (dias restantes) e _prazos_avisar; regressão iter134 (CV-06/CV-02). IA real. Limpa só ids criados."""
import io
import os
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

HERE = os.path.dirname(os.path.abspath(__file__))
CRIADOS = {"users": [], "docs": []}
EST = {}
RELATO = "TEST_ Recebi a carta de indeferimento da aposentadoria por idade rural em 10/11/2026. Trabalhei na roça de 1990 a 2005 com meu pai."
ID, CARTA, CNIS, PROPRIO = "Documento de identidade com foto (RG ou CNH) e CPF", "Carta de indeferimento ou decisão do INSS", "Extrato do CNIS", "Este recurso, em PDF"


def _hoje():
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo(os.environ.get("TZ_NAME") or "America/Sao_Paulo")).date()


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for u in CRIADOS["users"]:
        DB.servico_pedidos.delete_many({"user_id": u})
        for pid in DB.pecas.distinct("peca_id", {"user_id": u}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for col in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_questionarios", "peca_sugestoes", "prazos"):
            DB[col].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})


@pytest.fixture(scope="module")
def cli():
    """Cliente TEST_ sem nenhum documento enviado."""
    email = f"test_it135c_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It135 Cliente", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_pd_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": "recurso-negativa", "status": "pago",
                                   "centavos": 1, "nome": "TEST_", "created_at": datetime.now(timezone.utc)})
    dids = []  # carta e CNIS exigidos pelo portão G2; apagados (soft) depois de gerar a peça
    for k in ("carta_inss", "cnis"):
        dids.append(f"TEST_doc_{uuid.uuid4().hex[:8]}")
        DB.documents.insert_one({"doc_id": dids[-1], "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
    return {"h": h, "uid": uid, "docs": dids}


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login admin falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _resp():
    return {q["id"]: ("TEST_ 10/11/2026" if q["tipo"] == "texto" else q["opcoes"][0]["id"]) for q in EST["q"]["perguntas"]}


def _peca(cli):
    return next(x for x in requests.get(f"{BASE}/pecas", headers=cli["h"], timeout=30).json() if x["peca_id"] == EST["p"]["peca_id"])


def _falta(p):
    return {a["documento"]: a["falta"] for a in p["anexos"]}


# --- base curada: BE-09/BE-10 voltaram, LC 142/2013 nos atos, rotas admin
class TestBase:
    def test_helper_fora_de_uso(self):
        out = subprocess.run([sys.executable, os.path.join(HERE, "iter135_base_check.py")], capture_output=True, text=True, timeout=120).stdout
        print(out[-600:])
        assert '"fora_de_uso": ["BE-23", "BE-24"]' in out and '"lc142_em_atos": true' in out

    def test_saude_servidor(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada/saude", headers=adm, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["contagem"]["fora_de_uso"] == ["BE-23", "BE-24"]

    def test_admin_base_curada(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada", headers=adm, timeout=60)
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), dict) and r.json()


# --- aviso de tese reprovada: deficiência não, vida toda sim
class TestReprovadas:
    def test_questionario(self, cli):
        r = requests.post(f"{BASE}/pecas/questionario", json={"slug": "recurso-negativa", "relato": RELATO}, headers=cli["h"], timeout=200)
        assert r.status_code == 200, r.text
        EST["q"] = r.json()

    def _av(self, cli, nota):
        q = EST["q"]
        r = requests.post(f"{BASE}/pecas/questionario/{q['q_id']}/avaliar", json={"respostas": _resp(), "notas": {q["perguntas"][0]["id"]: nota}, "observacoes": nota},
                          headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        return r.json()["avisos"]

    def test_deficiencia_sem_aviso(self, cli):
        av = self._av(cli, "sou pessoa com deficiência e quero me aposentar")
        print("pcd:", av)
        assert not any("não será usado" in a for a in av), av

    def test_vida_toda_com_aviso(self, cli):
        av = self._av(cli, "quero a revisão da vida toda")
        print("rvt:", av)
        assert any("não será usado" in a for a in av), av


# --- anexos com falta real; CNIS enviado; emitir; arquivos
class TestAnexos:
    def test_gera_peca(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": RELATO, "q_id": EST["q"]["q_id"], "respostas": _resp(), "notas": {},
                                                 "observacoes": "TEST_ trabalhei na roça com meu pai"}, headers=cli["h"], timeout=280)
        assert r.status_code == 200, r.text
        EST["p"] = r.json()

    def test_com_carta_so_carta_ok(self, cli):
        f = _falta(_peca(cli))
        print("anexos carta+cnis:", f)
        assert f[CARTA] is False and f[CNIS] is False and f[ID] is True and f[PROPRIO] is False

    def test_sem_docs_tudo_falta(self, cli):
        DB.documents.update_many({"doc_id": {"$in": cli["docs"]}}, {"$set": {"deleted_at": datetime.now(timezone.utc)}})
        f = _falta(_peca(cli))
        print("anexos sem docs:", f)
        assert f[PROPRIO] is False and f[ID] is True and f[CARTA] is True and f[CNIS] is True

    @pytest.mark.parametrize("fmt", ["pdf", "docx"])
    def test_arquivo_antes_de_emitir_409(self, cli, fmt):
        r = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": fmt}, headers=cli["h"], timeout=60)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CV-06", r.text

    def test_envia_cnis_deixa_de_faltar(self, cli):
        up = requests.post(f"{BASE}/upload", files={"file": ("TEST_cnis.pdf", io.BytesIO(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"), "application/pdf")},
                           data={"kind": "cnis"}, headers=cli["h"], timeout=90)
        assert up.status_code == 200, up.text
        assert up.json()["kind"] == "cnis"
        f = _falta(_peca(cli))
        print("anexos com cnis:", f)
        assert f[CNIS] is False and f[ID] is True and f[CARTA] is True and f[PROPRIO] is False

    def test_emitir_e_travar(self, cli):
        r = requests.post(f"{BASE}/pecas/{EST['p']['peca_id']}/validar", json={"nome": "TEST_ Cliente", "aceite": True}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        e = requests.post(f"{BASE}/pecas/{EST['p']['peca_id']}/editar", json={"secoes": EST["p"]["secoes"]}, headers=cli["h"], timeout=30)
        assert e.status_code == 409 and e.json()["detail"]["codigo"] == "CV-02", e.text

    def test_docx_falta(self, cli):
        d = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": "docx"}, headers=cli["h"], timeout=60)
        assert d.status_code == 200, d.text
        z = zipfile.ZipFile(io.BytesIO(d.content))
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
        import re
        txt = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"</w:p>", "\n", xml)).split(" "))
        linhas = [" ".join(x.split()) for x in txt.split("\n") if x.strip()]
        rel = {k: next((l for l in linhas if k in l), "") for k in (PROPRIO, "(RG ou CNH)", "Carta de indeferimento", "Extrato do CNIS")}
        print("docx:", rel)
        assert "ainda falta enviar" in rel["(RG ou CNH)"] and "ainda falta enviar" in rel["Carta de indeferimento"]
        assert "ainda falta enviar" not in rel["Extrato do CNIS"] and "ainda falta enviar" not in rel[PROPRIO]

    def test_pdf_falta(self, cli):
        f = requests.get(f"{BASE}/pecas/{EST['p']['peca_id']}/arquivo", params={"formato": "pdf"}, headers=cli["h"], timeout=60)
        assert f.status_code == 200 and f.content[:4] == b"%PDF"
        from pypdf import PdfReader
        txt = " ".join(" ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(f.content)).pages).split())
        i = txt.find("DOCUMENTOS PARA ANEXAR AO RECURSO")
        bloco = txt[i:i + 900]
        print("pdf:", bloco)
        assert i >= 0 and "(ainda falta enviar)" in bloco
        assert "Extrato do CNIS (ainda falta enviar)" not in bloco and "Este recurso, em PDF (ainda" not in bloco


# --- prazo do recurso
class TestPrazo:
    def _set(self, cli, dias):
        r = requests.post(f"{BASE}/prazos/recurso", json={"data_carta": (_hoje() - timedelta(days=dias)).isoformat()}, headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        return r.json()["prazo"]

    def test_25_dias_faltam_5(self, cli):
        p = self._set(cli, 25)
        assert p["dias_restantes"] == 5 and p["urgente"] is True and p["vencido"] is False, p
        g = requests.get(f"{BASE}/prazos/recurso", headers=cli["h"], timeout=30).json()["prazo"]
        assert g["dias_restantes"] == 5

    def test_avisar_notifica(self, cli):
        out = subprocess.run([sys.executable, os.path.join(HERE, "iter121_prazo_avisar_run.py")], capture_output=True, text=True, timeout=200, cwd=os.path.dirname(HERE))
        assert "ok" in out.stdout, out.stderr[-800:]
        n = list(DB.notifications.find({"user_id": cli["uid"], "title": "Prazo do recurso"}, {"_id": 0}))
        if not n:
            n = [x for x in DB.notifications.find({"user_id": cli["uid"]}, {"_id": 0}) if "Prazo" in str(x)]
        print("notifs:", n)
        assert len(n) == 1, n  # idempotente: helper roda 2x
        assert DB.prazos.find_one({"user_id": cli["uid"], "tipo": "recurso"})["avisos"] == [5]

    def test_5_dias_nao_urgente(self, cli):
        p = self._set(cli, 5)
        assert p["dias_restantes"] == 25 and p["urgente"] is False, p

    def test_data_futura_422(self, cli):
        r = requests.post(f"{BASE}/prazos/recurso", json={"data_carta": (_hoje() + timedelta(days=2)).isoformat()}, headers=cli["h"], timeout=30)
        assert r.status_code == 422
