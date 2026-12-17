# Iter343: DJEN coletar (mensagem clara do repasse), prazo com um toque (publicação semeada), chave da Página do escritório.
# Requer: python /app/backend/tests/ui_setup_iter341_djen.py setup (gera /tmp/iter341.json)
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def st():
    if not os.path.exists("/tmp/iter341.json"):
        pytest.skip("rode ui_setup_iter341_djen.py setup")
    return json.load(open("/tmp/iter341.json"))


def H(tok, oid):
    return {"Authorization": f"Bearer {tok}", "X-Office-Id": oid, "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def dono(st):
    return H(st["escritorio"]["token"], st["escritorio"]["office_id"])


@pytest.fixture(scope="module")
def pub(st):
    oid = st["escritorio"]["office_id"]
    pid = f"TEST_{uuid.uuid4().hex[:10]}"
    hoje = datetime.now(timezone(timedelta(hours=-3))).date()
    db.djen_publicacoes.insert_one({"office_id": oid, "id": pid, "processo": "TEST_0001234-56.2026.8.26.0100", "tribunal": "TJSP", "orgao": "1ª Vara",
                                    "tipo": "Intimação", "disponibilizacao": hoje.isoformat(), "texto": "TEST_ texto da intimação", "oab": "123456",
                                    "uf": "SP", "link": "", "hash": "", "em": datetime.now(timezone.utc), "prazo_criado": False})
    yield pid
    db.djen_publicacoes.delete_one({"office_id": oid, "id": pid})
    db.office_crm_tarefas.delete_many({"office_id": oid, "publicacao_id": pid})


class TestDjenColetar:
    def test_add_oab(self, dono):
        r = requests.post(f"{API}/office/djen/oabs", headers=dono, json={"numero": "123456", "uf": "SP", "apelido": "TEST_ Fulano"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["numero"] == "123456"
        g = requests.get(f"{API}/office/djen", headers=dono, timeout=30).json()
        assert g["ativas"] == 1 and g["oabs"][0]["apelido"] == "TEST_ Fulano"

    def test_coletar_mensagem_clara(self, dono):
        r = requests.post(f"{API}/office/djen/coletar", headers=dono, timeout=180)
        print("coletar", r.status_code, r.text[:400])
        if r.status_code == 200:
            return  # repasse já atualizado
        assert r.status_code == 424, r.text
        t = r.json()["detail"]["texto"]
        assert "Buscar publicações agora" in t and "proxy" not in t.lower() and "celular" not in t, t  # aviso neutro, sem orientação interna
        g = requests.get(f"{API}/office/djen", headers=dono, timeout=30).json()
        assert g["ultima_falha"] == t


class TestDjenPrazo:
    def test_lista_pub_semeada(self, dono, pub):
        r = requests.get(f"{API}/office/djen/publicacoes", headers=dono, timeout=30)
        assert r.status_code == 200
        p = next(x for x in r.json()["publicacoes"] if x["id"] == pub)
        assert p["prazo_criado"] is False and len(p["prazo_sugerido"]) == 10

    def test_prazo_invalido(self, dono, pub):
        assert requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": pub, "vence": "31/12/2026"}, timeout=30).status_code == 422
        assert requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": "TEST_naoexiste", "vence": "2026-12-30"}, timeout=30).status_code == 404

    def test_criar_prazo(self, st, dono, pub):
        vence = (date.today() + timedelta(days=10))
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": pub, "vence": vence.isoformat()}, timeout=30)
        assert r.status_code == 200, r.text
        tid = r.json()["tarefa_id"]
        t = db.office_crm_tarefas.find_one({"tarefa_id": tid}, {"_id": 0})
        assert t and t["origem"] == "djen" and t["categoria"] == "prazo" and t["publicacao_id"] == pub
        assert t["processo"].startswith("TEST_0001234")
        p = db.djen_publicacoes.find_one({"office_id": st["escritorio"]["office_id"], "id": pub})
        assert p["prazo_criado"] is True
        m = requests.get(f"{API}/office/djen/prazos", headers=dono, params={"mes": vence.strftime("%Y-%m")}, timeout=30).json()
        assert any(x["tarefa_id"] == tid and x["dia"] == vence.isoformat() for x in m["prazos"]), m
        g = requests.get(f"{API}/office/djen/publicacoes", headers=dono, timeout=30).json()
        assert next(x for x in g["publicacoes"] if x["id"] == pub)["prazo_criado"] is True

    def test_prazo_outro_espaco_404(self, st, pub):
        h = H(st["contabil"]["token"], st["contabil"]["office_id"])
        r = requests.post(f"{API}/office/djen/prazo", headers=h, json={"publicacao_id": pub, "vence": "2026-12-30"}, timeout=30)
        assert r.status_code in (403, 404), r.text

    def test_prazo_sem_login(self, st, pub):
        r = requests.post(f"{API}/office/djen/prazo", headers={"X-Office-Id": st["escritorio"]["office_id"]}, json={"publicacao_id": pub, "vence": "2026-12-30"}, timeout=30)
        assert r.status_code == 401


class TestPagina:
    def test_toggle(self, dono):
        g = requests.get(f"{API}/office/pagina", headers=dono, timeout=30)
        assert g.status_code == 200, g.text
        f = g.json()
        slug = f.get("slug") or f.get("sugestao_slug") or f"test-i343-{uuid.uuid4().hex[:6]}"
        body = {"slug": slug, "sobre": "TEST_ sobre", "whatsapp": "", "email": "", "cidade": ""}
        for pub_ in (True, False):
            r = requests.post(f"{API}/office/pagina", headers=dono, json={**body, "publicada": pub_}, timeout=30)
            assert r.status_code == 200, r.text
            assert requests.get(f"{API}/office/pagina", headers=dono, timeout=30).json()["publicada"] is pub_
