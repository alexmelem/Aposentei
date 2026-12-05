"""Iter130: Saúde da base (admin), envio de planilha, segundo grau (GR-01/GR-02/402), peça de 2º grau com IA real,
pedido de documento por ponto e ressalva/trava no PDF/DOCX. Limpa só os ids criados aqui."""
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

from test_iter123_servicos_perfis import BASE, DB

AL14 = {"PR-04", "PR-05", "PR-06", "PR-07", "PR-08", "PR-10", "PR-11", "PR-13", "PR-14"}
FORA = {"BE-23", "BE-24"}  # BE-09/BE-10 (LC 142/2013) aprovadas pela curadoria
CRIADOS = {"users": [], "docs": [], "pedidos": [], "pecas": [], "arquivos_inicio": None}
EST = {}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _doc(uid, kind):
    did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
    DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
    CRIADOS["docs"].append(did)


def _pedido(uid, grau=None):
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "centavos": 1, "nome": "TEST_",
                                   "created_at": datetime.now(timezone.utc), **({"grau": grau} if grau else {})})
    CRIADOS["pedidos"].append(pid)


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def cli():
    email = f"test_it130_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It130", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    CRIADOS["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    yield {"h": h, "uid": uid, "email": email}
    # limpeza só pelos ids criados
    for d in CRIADOS["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for p in CRIADOS["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for u in CRIADOS["users"]:
        DB.servico_pedidos.delete_many({"user_id": u})
        for pid in DB.pecas.distinct("peca_id", {"user_id": u}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents"):
            DB[c].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})


# --- Saúde da base (admin)
class TestSaude:
    def test_saude(self, admin_h):
        r = requests.get(f"{BASE}/admin/base-curada/saude", headers=admin_h, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["saude"] = d
        assert set(d["resumo"]) >= {"bloqueantes", "alertas", "confere"}
        c = d["contagem"]
        assert c["indice"] == 150 and c["fichas_aprovadas"] == 148, c
        assert set(c["fora_de_uso"]) == FORA, c
        al = next(v for v in d["verificacoes"] if v["codigo"] == "AL-14")
        assert {a["registro"] for a in al["achados"]} == AL14, al
        assert len(d["pendencias"]["fichas"]) == 0, len(d["pendencias"]["fichas"])  # curadoria aprovou as 148 fichas
        assert set(d["pendencias"]) == {"atos", "teses", "fichas", "pontos"}
        assert d["divergencias"] and all(x["estado"] == "aberta" for x in d["divergencias"])
        assert d["trava"] == "BASE-TRAVADA-2026-12-04"
        assert d["ultima_revisao"] and d["ultima_revisao"].get("em")

    def test_revisar(self, admin_h):
        antes = DB.base_revisoes.count_documents({})
        r = requests.post(f"{BASE}/admin/base-curada/revisar", headers=admin_h, timeout=60)
        assert r.status_code == 200, r.text
        assert DB.base_revisoes.count_documents({}) == antes + 1
        assert r.json()["ultima_revisao"]["origem"] == "manual"

    def test_nao_admin(self, cli):
        assert requests.get(f"{BASE}/admin/base-curada/saude", headers=cli["h"], timeout=30).status_code in (401, 403)
        assert requests.post(f"{BASE}/admin/base-curada/revisar", headers=cli["h"], timeout=30).status_code in (401, 403)
        assert requests.get(f"{BASE}/admin/base-curada/saude", timeout=30).status_code in (401, 403)


# --- Envio de planilha
class TestPlanilha:
    def test_invalida(self, admin_h):
        CRIADOS["arquivos_inicio"] = datetime.now(timezone.utc)
        v0 = EST["saude"]["versao"]
        r = requests.post(f"{BASE}/admin/base-curada/planilha", headers=admin_h, data={"tipo": "indice"},
                          files={"file": ("TEST_ruim.xlsx", b"isto nao e xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "planilha_invalida", r.text
        r = requests.post(f"{BASE}/admin/base-curada/planilha", headers=admin_h, data={"tipo": "indice"}, files={"file": ("TEST_x.txt", b"abc", "text/plain")}, timeout=60)
        assert r.status_code == 422, r.text
        r = requests.post(f"{BASE}/admin/base-curada/planilha", headers=admin_h, data={"tipo": "outro"}, files={"file": ("TEST_x.xlsx", b"abc", "text/plain")}, timeout=60)
        assert r.status_code == 422, r.text
        s = requests.get(f"{BASE}/admin/base-curada/saude", headers=admin_h, timeout=60).json()
        assert s["versao"] == v0 and s["contagem"]["indice"] == 150
        assert DB.base_arquivos.count_documents({"nome": {"$in": ["TEST_ruim.xlsx", "TEST_x.txt", "TEST_x.xlsx"]}}) == 0

    def test_valida_indice(self, admin_h):
        data = (Path(__file__).parent.parent / "data" / "Indice_Mestre_Fichas_v2.xlsx").read_bytes()
        try:
            r = requests.post(f"{BASE}/admin/base-curada/planilha", headers=admin_h, data={"tipo": "indice"},
                              files={"file": ("TEST_Indice_Mestre_Fichas_v2.xlsx", data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, timeout=90)
            assert r.status_code == 200, r.text
            d = r.json()
            assert any(a["nome"] == "TEST_Indice_Mestre_Fichas_v2.xlsx" and a["tipo"] == "indice" and a["ativo"] for a in d["arquivos"]), d["arquivos"]
            assert all("bytes" not in a for a in d["arquivos"])
            assert d["contagem"]["indice"] == 150 and d["versao"] == EST["saude"]["versao"]
            assert "planilha" in d["ultima_revisao"]["origem"]
        finally:
            DB.base_arquivos.delete_many({"nome": "TEST_Indice_Mestre_Fichas_v2.xlsx", "em": {"$gte": CRIADOS["arquivos_inicio"]}})


# --- Segundo grau
class TestSegundoGrau:
    def test_pagina_sem_primeiro(self, cli):
        _pedido(cli["uid"])
        _doc(cli["uid"], "cnis"); _doc(cli["uid"], "carta_inss")
        r = requests.get(f"{BASE}/servicos/recurso-negativa/pagina", headers=cli["h"], timeout=30)
        assert r.status_code == 200, r.text
        sg = r.json()["segundo"]
        EST["preco"] = r.json()["item"].get("preco_centavos")
        assert set(sg) >= {"aplica", "tem_primeiro", "tem_decisao", "pedido", "liberado", "pode_contratar"}
        assert sg["aplica"] and not sg["tem_primeiro"] and not sg["tem_decisao"] and not sg["pode_contratar"] and not sg["liberado"]

    def test_gr01(self, cli):
        r = requests.post(f"{BASE}/servicos/recurso-negativa/pedido", json={"forma": "PIX", "grau": "segundo_grau"}, headers=cli["h"], timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "GR-01", r.text

    def test_gr02(self, cli):
        pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"  # peça de 1º grau plantada (sem grau = primeiro), igual à antiga
        DB.pecas.insert_one({"peca_id": pid, "user_id": cli["uid"], "office_id": None, "slug": "recurso-negativa", "tipo": "recurso_guiado", "versao": 1,
                             "especie_chave": "nao_informada", "base_peca_id": None, "titulo": "TEST_ 1º grau", "secoes": [], "created_at": datetime.now(timezone.utc)})
        r = requests.post(f"{BASE}/servicos/recurso-negativa/pedido", json={"forma": "PIX", "grau": "segundo_grau"}, headers=cli["h"], timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "GR-02", r.text
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau", "relato": "TEST_"}, headers=cli["h"], timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "GR-02", r.text

    def test_com_decisao_nao_pago_402(self, cli):
        _doc(cli["uid"], "decisao_junta")
        sg = requests.get(f"{BASE}/servicos/recurso-negativa/pagina", headers=cli["h"], timeout=30).json()["segundo"]
        assert sg["tem_primeiro"] and sg["tem_decisao"] and sg["pode_contratar"] and not sg["liberado"], sg
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau", "relato": "TEST_"}, headers=cli["h"], timeout=60)
        assert r.status_code == 402, r.text
        # sem CPF: não chega na operadora de pagamento
        r = requests.post(f"{BASE}/servicos/recurso-negativa/pedido", json={"forma": "PIX", "grau": "segundo_grau"}, headers=cli["h"], timeout=30)
        assert r.status_code == 422 and r.json()["detail"] == "cpf_obrigatorio", r.text

    def test_admin_isento_mesmo_preco(self, cli):
        # conta TEST_ promovida a admin (só no registro criado aqui) para provar isenção e o mesmo preço
        DB.users.update_one({"user_id": cli["uid"]}, {"$set": {"role": "admin"}})
        try:
            r = requests.post(f"{BASE}/servicos/recurso-negativa/pedido", json={"forma": "PIX", "grau": "segundo_grau"}, headers=cli["h"], timeout=30)
            assert r.status_code == 200, r.text
            p = r.json()
            CRIADOS["pedidos"].append(p["pedido_id"])
            assert p["grau"] == "segundo_grau" and p["status"] == "pago" and p["isento"] is True
            assert p["centavos"] == EST["preco"], (p["centavos"], EST["preco"])
            assert "(segundo grau)" in p["nome"]
            sg = requests.get(f"{BASE}/servicos/recurso-negativa/pagina", headers=cli["h"], timeout=30).json()
            assert sg["segundo"]["liberado"] and sg["segundo"]["pedido"]["pedido_id"] == p["pedido_id"]
            assert (sg["pedido"] or {}).get("grau") != "segundo_grau", "pedido do 1º grau não pode ser o de 2º"
        finally:
            DB.users.update_one({"user_id": cli["uid"]}, {"$set": {"role": "user"}})

    def test_gera_segundo_grau(self, cli):
        _pedido(cli["uid"], "segundo_grau")
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau",
                                                 "relato": "TEST_ A Junta de Recursos manteve a negativa em 20/11/2026. Trabalhei na roça de 1990 a 2000 com meu pai."},
                          headers=cli["h"], timeout=300)
        assert r.status_code == 200, r.text
        p = r.json()
        EST["peca"] = p
        json.dump(p, open("/tmp/it130_peca.json", "w"), ensure_ascii=False, indent=1)
        assert p["grau"] == "segundo_grau"  # carimbo interno não vai ao cliente
        cb = DB.pecas.find_one({"peca_id": p["peca_id"]})["carimbo"]
        assert cb["grau"] == "segundo_grau" and cb["trava"] == "BASE-TRAVADA-2026-12-04" and cb["termo"] == "TC-2026-01"
        assert DB.pecas.count_documents({"user_id": cli["uid"], "grau": {"$ne": "segundo_grau"}}) == 1  # 1º grau intacta, separada

    def test_segundo_unica_por_grau(self, cli):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "grau": "segundo_grau", "relato": "TEST_"}, headers=cli["h"], timeout=300)
        assert r.status_code == 409 and r.json()["detail"] == "peca_ja_gerada", r.text

    def test_pontos_sem_al14(self):
        p = EST["peca"]
        cods = {x["codigo"] for x in p["pontos"]}
        assert cods and not (cods & AL14), cods
        for x in p["pontos"]:
            if x["estado"] == "levantado":
                assert x.get("documento") and x.get("pergunta"), x

    def test_candidatas(self):
        c = DB.pecas.find_one({"peca_id": EST["peca"]["peca_id"]})["candidatas"]  # interno
        assert not ({x["codigo"] for x in c} & FORA), c
        for x in c:
            assert x.get("ficha") and x.get("resposta"), x
            if x["ficha"] != "APROVADA":
                assert "fundamenta" in x["resposta"].lower() or "revis" in x["resposta"].lower(), x["resposta"]

    def test_notificacao(self, cli):
        lev = [x for x in EST["peca"]["pontos"] if x["estado"] == "levantado"]
        n = DB.notifications.find_one({"user_id": cli["uid"], "title": "Documentos que fortalecem o seu recurso"}) or \
            DB.notifications.find_one({"user_id": cli["uid"], "titulo": "Documentos que fortalecem o seu recurso"})
        assert (n is not None) == bool(lev), (n, len(lev))

    def test_pdf_docx(self, cli):
        from pypdf import PdfReader
        import docx
        pid = EST["peca"]["peca_id"]
        requests.post(f"{BASE}/pecas/{pid}/validar", json={"nome": "TEST titular", "aceite": True}, headers=cli["h"], timeout=60)  # emite antes de baixar
        r = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=pdf", headers=cli["h"], timeout=60)
        assert r.status_code == 200, r.text
        txt = re.sub(r"\s+", " ", " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(r.content)).pages))
        d = requests.get(f"{BASE}/pecas/{pid}/arquivo?formato=docx", headers=cli["h"], timeout=60)
        assert d.status_code == 200
        dtx = re.sub(r"\s+", " ", " ".join(pp.text for pp in docx.Document(io.BytesIO(d.content)).paragraphs))
        for t in (txt, dtx):
            assert "Ressalva: consulta à base em" in t, t[-800:]
            assert "trava: BASE-TRAVADA-2026-12-04; termo: TC-2026-01" in t, t[-800:]
            assert "Grau: segundo grau" in t
            for cod in AL14:
                assert f"• {cod} " not in t
