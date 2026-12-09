# iter229: página /api/assinar, créditos do catálogo (1 com IA / 0 sem IA), usuário extra 49,90,
# troca de perfil sem senha (/me/perfil-inicial) e assinatura compartilhada entre espaços da conta.
import os
import random
import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
import sys
sys.path.insert(0, "/app/backend")
import cobranca as COB  # noqa: E402

CONS = {"cpf": "998.569.829-01", "pin": "0482"}
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}


def _cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
            n.append(0 if s % 11 < 2 else 11 - s % 11)
        d = "".join(map(str, n))
        if len(set(d)) > 1:
            return d


def _ses(token):
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return s


# ---------------- página pública de assinatura
class TestAssinar:
    def test_pagina(self):
        r = requests.get(f"{BASE_URL}/api/assinar", timeout=20)
        assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")
        h = r.text
        for t in ("Básico", "Intermediário", "Pró", "49,90", "149,90", "229,90", "Usuário extra", "Mensal", "Semestral", "Anual",
                  "/api/web/planos", "/api/web/", "Usar o Aposentei! no computador"):
            assert t in h, t
        assert re.search(r"5 créditos", h) and re.search(r"10 créditos", h) and re.search(r"20 créditos", h)
        assert "data-s='134.91'" in h and "data-a='119.92'" in h  # Intermediário -10% / -20%
        assert "-10%" in h or "−10%" in h or "10%" in h

    def test_web_app(self):
        r = requests.get(f"{BASE_URL}/api/web/", timeout=20)
        assert r.status_code == 200 and "<html" in r.text.lower()
        r2 = requests.get(f"{BASE_URL}/api/web/planos", timeout=20)
        assert r2.status_code == 200 and "<html" in r2.text.lower()


# ---------------- créditos do catálogo
class TestCreditos:
    def test_catalogo_cobranca(self):
        for perfil, itens in COB.CATALOGO.items():
            for it in itens:
                if isinstance(it, dict) and it.get("slug") and it.get("creditos") is not None:
                    assert it["creditos"] == (0 if it["slug"] in COB.SEM_IA else 1), (perfil, it["slug"], it["creditos"])
        assert COB.precos_atuais()["usuario_extra"] == 49.9

    def test_catalogo_api(self):
        for p in ("escritorio", "contabil", "empresa"):
            r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": p}, timeout=20)
            assert r.status_code == 200, r.text
            for it in r.json()["itens"]:
                if it.get("creditos") is not None:
                    assert it["creditos"] in (0, 1), (p, it["slug"], it["creditos"])

    def test_catalogo_motor_sem_ia_mostra_zero(self):
        # motores de cálculo (server.py: _cob.SEM_IA.update(_mot.MOTOR_DE)) não cobram; a tabela deve mostrar 0
        r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": "escritorio"}, timeout=20)
        ruins = [(i["slug"], i["creditos"]) for i in r.json()["itens"] if i.get("usa_ia") is False and i.get("creditos")]
        assert not ruins, ruins

    def test_espaco_servicos_owner(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
        if r.status_code != 200:
            pytest.skip("owner login falhou")
        s = _ses(r.json().get("session_token") or r.json().get("token"))
        r = s.get(f"{BASE_URL}/api/espaco/servicos", timeout=20)
        assert r.status_code == 200, r.text
        svs = r.json()["servicos"]
        import motores as MOT
        sem = COB.SEM_IA | set(MOT.MOTOR_DE)
        assert svs and all(x["creditos"] == (0 if x["slug"] in sem else 1) for x in svs), [(x["slug"], x["creditos"]) for x in svs]


# ---------------- troca de perfil sem senha
class TestPerfilInicial:
    def test_consumidor_troca(self):
        r = requests.post(f"{BASE_URL}/api/auth/pin/entrar", json=CONS, timeout=20)
        if r.status_code != 200:
            pytest.skip(f"pin login falhou {r.status_code}")
        tok = r.json().get("session_token") or r.json().get("token")
        uid = (r.json().get("user") or {}).get("user_id")
        orig = (DB.users.find_one({"user_id": uid}, {"perfil_inicial": 1}) or {}).get("perfil_inicial")
        s = _ses(tok)
        try:
            for p in ("contabil", "consumidor", "escritorio"):
                r = s.post(f"{BASE_URL}/api/me/perfil-inicial", json={"perfil": p}, timeout=20)
                assert r.status_code == 200, r.text
                assert r.json()["perfil"] == p
                assert DB.users.find_one({"user_id": uid})["perfil_inicial"] == p
            assert s.get(f"{BASE_URL}/api/auth/me", timeout=20).status_code == 200  # sessão continua válida
        finally:
            DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": orig}} if orig else {"$unset": {"perfil_inicial": ""}})

    def test_owner_troca_ativa_espaco(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
        if r.status_code != 200:
            pytest.skip("owner login falhou")
        uid = r.json()["user"]["user_id"]
        s = _ses(r.json().get("session_token") or r.json().get("token"))
        orig = (DB.users.find_one({"user_id": uid}, {"perfil_inicial": 1}) or {}).get("perfil_inicial")
        try:
            r = s.post(f"{BASE_URL}/api/me/perfil-inicial", json={"perfil": "consumidor"}, timeout=20)
            assert r.status_code == 200 and r.json()["espaco"] is None
            r = s.post(f"{BASE_URL}/api/me/perfil-inicial", json={"perfil": "escritorio"}, timeout=20)
            assert r.status_code == 200, r.text
            esp = r.json()["espaco"]
            assert esp, r.json()
            lst = s.get(f"{BASE_URL}/api/espacos", timeout=20).json()["espacos"]
            assert any(e["office_id"] == esp and e["atual"] for e in lst)
        finally:
            DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": orig}} if orig else {"$unset": {"perfil_inicial": ""}})


# ---------------- assinatura compartilhada entre espaços
@pytest.fixture(scope="module")
def conta():
    cpf = _cpf()
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_Compartilha", "pin": "1357", "aceite": True}, timeout=20)
    assert r.status_code == 200, r.text
    uid, s = r.json()["user"]["user_id"], _ses(r.json()["session_token"])
    a = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST_Esp_Assinado"}, timeout=20).json()["office_id"]
    b = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "contabil", "nome": "TEST_Esp_SemAssinatura"}, timeout=20).json()["office_id"]
    t = datetime.now(timezone.utc)
    DB.subscriptions.insert_one({"office_id": a, "status": "ativa", "ilimitado": True, "plano": "ilim_escritorio", "periodicidade": "mensal",
                                 "pago_ate": t + timedelta(days=30), "ciclo_inicio": t, "cancelada_em": None, "TEST": True})
    yield {"uid": uid, "s": s, "a": a, "b": b}
    DB.subscriptions.delete_many({"office_id": {"$in": [a, b]}})
    DB.consumos.delete_many({"office_id": {"$in": [a, b]}})
    DB.ilim_pf_usos.delete_many({"user_id": uid})
    DB.office_members.delete_many({"office_id": {"$in": [a, b]}})
    DB.offices.delete_many({"office_id": {"$in": [a, b]}})
    DB.acesso_espaco_log.delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})


class TestCompartilhada:
    def test_consumo_no_espaco_sem_assinatura(self, conta):
        s, a, b = conta["s"], conta["a"], conta["b"]
        assert s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": b}, timeout=20).status_code == 200
        svs = s.get(f"{BASE_URL}/api/espaco/servicos", timeout=20).json()["servicos"]
        usado = None
        for x in [x for x in svs if x["creditos"] == 1 and x.get("pode")]:
            r = s.post(f"{BASE_URL}/api/espaco/servico/{x['slug']}/usar", json={"key": f"TEST_{uuid.uuid4().hex[:8]}"}, timeout=30)
            if r.status_code == 200 and r.json().get("status") == "na_ferramenta":
                continue
            assert r.status_code == 200, (x["slug"], r.status_code, r.text)
            usado = x["slug"]
            break
        assert usado, "nenhum serviço com IA consumível no espaço B"
        c = DB.consumos.find_one({"servico": usado, "autor": conta["uid"]})
        assert c and c["office_id"] == a and c["status"] == "ilimitado", c
        conta["usado_b"] = usado

    def test_pagina_servico_mostra_assinatura(self, conta):
        s = conta["s"]
        s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": conta["b"]}, timeout=20)
        slug = conta.get("usado_b") or "conferencia-evento-folha"
        r = s.get(f"{BASE_URL}/api/espaco/servico/{slug}/pagina", timeout=20)
        assert r.status_code == 200, r.text
        j = r.json()
        print("pagina B:", {k: j.get(k) for k in ("ilimitado", "limite_mes", "usos_mes", "saldo")})
        assert j["ilimitado"] is True and j["limite_mes"] == 5, j

    def test_consumidor_liberado_pela_assinatura_do_escritorio(self, conta):
        s = conta["s"]
        import catalogo as K
        sem_ia = COB.SEM_IA | {"conferencia-carta", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario"}
        cand = [i for i in K.vitrine(COB.CATALOGO) if i.get("slug") not in sem_ia and i.get("modelo") == "avulso" and i.get("preco_centavos")]
        assert cand, "sem serviço do consumidor"
        r = s.post(f"{BASE_URL}/api/servicos/{cand[0]['slug']}/usar-ilimitado", timeout=20)
        assert r.status_code == 200, (cand[0]["slug"], r.text)
        assert DB.ilim_pf_usos.find_one({"user_id": conta["uid"], "slug": cand[0]["slug"]})["creditos"] == 1
        j = r.json()
        print("uso pf:", j)
        assert j["plano"] == "ilim_escritorio" and j["limite"] == 5
        assert j["usados"] >= 2  # 1 do consumidor + 1 do escritório no mês
