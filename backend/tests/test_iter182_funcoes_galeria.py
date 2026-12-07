# Iter 182: Galeria da página web (admin + público) e "Minhas funções" (consumidor + profissional), reenvio por e-mail e link de entrega
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
IMG = "img_2dc23f3b24c1"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


def _login_admin():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    return r.json().get("session_token") or r.json().get("token")


def _login_cliente():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"client login failed {r.status_code} {r.text[:200]}")
    return r.json().get("session_token") or r.json().get("token")


def _login_owner():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"owner login failed {r.status_code}")
    return r.json().get("session_token") or r.json().get("token")


def H(t):
    return {"Authorization": f"Bearer {t}"}


def _me(t):
    r = requests.get(f"{API}/auth/me", headers=H(t), timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    return j.get("user", j)


def _res_doc(uid, office_id, slug, case_id=None):
    rid = "TEST_" + uuid.uuid4().hex[:10]
    db.motor_resultados.insert_one({"rid": rid, "user_id": uid, "office_id": office_id, "case_id": case_id, "slug": slug, "dados": {},
                                    "resultado": {"titulo": "TEST_ Relatório", "resumo": [{"rotulo": "TEST_tempo", "valor": "30 anos"}],
                                                  "achados": [{"texto": "TEST_ achado"}], "roteiro": [{"onde": "Meu INSS", "texto": "TEST_ passo"}]},
                                    "em": datetime.now(timezone.utc)})
    return rid


# ---------------- Galeria
class TestGaleria:
    def test_galeria_flow(self):
        t = _login_admin()
        assert requests.post(f"{API}/admin/ai/imagens/img_naoexiste000/galeria", headers=H(t), json={"galeria": True}, timeout=30).status_code == 404
        assert requests.post(f"{API}/admin/ai/imagens/{IMG}/galeria", json={"galeria": True}, timeout=30).status_code in (401, 403)
        # garante fora primeiro
        requests.post(f"{API}/admin/ai/imagens/{IMG}/galeria", headers=H(t), json={"galeria": False, "legenda": ""}, timeout=30)
        try:
            r = requests.get(f"{API}/site/galeria/{IMG}", timeout=30)
            assert r.status_code == 404
            r = requests.post(f"{API}/admin/ai/imagens/{IMG}/galeria", headers=H(t), json={"galeria": True, "legenda": "TEST_ legenda <b>"}, timeout=30)
            assert r.status_code == 200, r.text
            assert any(x["id"] == IMG and x["legenda"] == "TEST_ legenda <b>" for x in r.json()["galeria"])
            r = requests.get(f"{API}/admin/ai/imagens-site", headers=H(t), timeout=30)
            assert any(x["id"] == IMG for x in r.json()["galeria"])
            r = requests.get(f"{API}/site/galeria/{IMG}", timeout=60)
            assert r.status_code == 200 and r.headers["content-type"].startswith("image/") and len(r.content) > 1000
            html = requests.get(f"{API}/conheca", timeout=30).text
            assert "<section id='galeria'>" in html and "<figure class='gia'>" in html
            assert "TEST_ legenda &lt;b&gt;" in html and "<b>" not in html.split("id='galeria'")[1][:3000].split("</section>")[0]
            # legenda > 140 -> 422
            assert requests.post(f"{API}/admin/ai/imagens/{IMG}/galeria", headers=H(t), json={"galeria": True, "legenda": "x" * 141}, timeout=30).status_code == 422
        finally:
            r = requests.post(f"{API}/admin/ai/imagens/{IMG}/galeria", headers=H(t), json={"galeria": False, "legenda": ""}, timeout=30)
            assert r.status_code == 200 and not any(x["id"] == IMG for x in r.json()["galeria"])
        assert requests.get(f"{API}/site/galeria/{IMG}", timeout=30).status_code == 404
        html = requests.get(f"{API}/conheca", timeout=30).text
        if not r.json()["galeria"]:
            assert "<section id='galeria'>" not in html


# ---------------- Consumidor: minhas funções + reenvio + entrega
class TestMinhasFuncoes:
    def test_consumidor_flow(self):
        t = _login_cliente()
        uid = _me(t)["user_id"]
        rid = _res_doc(uid, None, "relatorio-caso")
        tokens = []
        try:
            r = requests.get(f"{API}/minhas-funcoes", headers=H(t), timeout=60)
            assert r.status_code == 200, r.text
            j = r.json()
            assert j["perfil"] == "consumidor" and "plano" in j and isinstance(j["itens"], list)
            it = next(i for i in j["itens"] if i["slug"] == "relatorio-caso")
            for k in ("nome", "status_rotulo", "proximo", "resultados", "usar_em", "assinatura"):
                assert k in it
            assert it["status_rotulo"] == "Resultado pronto" and it["proximo"]["acao"] == "abrir"
            res = next(x for x in it["resultados"] if x["id"] == rid)
            assert res["tipo"] == "resultado" and res["resumo"] == ["TEST_tempo: 30 anos"] and res["arquivo"] == f"/api/motores/resultado/{rid}/pdf"
            # usar_em lista só o que já está contratado; o que falta vira sugestão com o motivo
            assert all(u["contratado"] for u in it["usar_em"])
            sg = {x["slug"]: x for x in j["sugestoes"]}
            assert "simulacao-beneficio" in sg and sg["simulacao-beneficio"]["porque"].startswith("Com o histórico conferido")
            for s in j["sugestoes"]:
                assert {"slug", "nome", "porque", "por_causa_de", "resultado", "preco_centavos"} <= set(s)
                assert s["slug"] not in {i["slug"] for i in j["itens"]}
            # arquivo abre com ?token=
            p = requests.get(f"{BASE_URL}{res['arquivo']}?token={t}", timeout=60)
            assert p.status_code == 200 and p.content[:4] == b"%PDF"
            # reenviar: e-mail inválido
            r = requests.post(f"{API}/minhas-funcoes/reenviar", headers=H(t), json={"tipo": "resultado", "id": rid, "email": "nao-e-email"}, timeout=30)
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "RE-01"
            # tipo inválido
            assert requests.post(f"{API}/minhas-funcoes/reenviar", headers=H(t), json={"tipo": "x", "id": rid, "email": "a@b.co"}, timeout=30).status_code == 422
            # id inexistente / de outro usuário
            other = _res_doc("TEST_outro_user", None, "relatorio-caso")
            try:
                r = requests.post(f"{API}/minhas-funcoes/reenviar", headers=H(t), json={"tipo": "resultado", "id": other, "email": "teste+aposentei@inssfacil.com"}, timeout=30)
                assert r.status_code == 404
            finally:
                db.motor_resultados.delete_one({"rid": other})
            # válido
            r = requests.post(f"{API}/minhas-funcoes/reenviar", headers=H(t), json={"tipo": "resultado", "id": rid, "email": "teste+aposentei@inssfacil.com"}, timeout=60)
            # o provedor de e-mail do preview pode recusar o endereço: aí a API avisa (RE-02) e não deixa link válido
            assert r.status_code in (200, 422), r.text
            if r.status_code == 422:
                assert r.json()["detail"]["codigo"] == "RE-02" and not db.entregas_links.find_one({"ref": rid})
                db.entregas_links.insert_one({"token": f"TEST_{rid}", "tipo": "resultado", "ref": rid, "filtro": {"user_id": uid, "office_id": None}, "email": "teste+aposentei@inssfacil.com",
                                              "em": datetime.now(timezone.utc), "expira": datetime.now(timezone.utc) + timedelta(days=7), "aberturas": []})
            else:
                assert r.json()["ok"] is True and r.json()["email"] == "teste+aposentei@inssfacil.com"
            e = db.entregas_links.find_one({"ref": rid}, sort=[("em", -1)])
            assert e and e["tipo"] == "resultado" and e["email"] == "teste+aposentei@inssfacil.com"
            tokens.append(e["token"])
            p = requests.get(f"{API}/entrega/{e['token']}", timeout=60)
            assert p.status_code == 200 and p.content[:4] == b"%PDF"
            assert len(db.entregas_links.find_one({"token": e["token"]})["aberturas"]) == 1
            assert requests.get(f"{API}/entrega/naoexiste123", timeout=30).status_code == 404
            # sem auth
            assert requests.get(f"{API}/minhas-funcoes", timeout=30).status_code in (401, 403)
        finally:
            db.motor_resultados.delete_one({"rid": rid})
            if tokens:
                db.entregas_links.delete_many({"token": {"$in": tokens}})


# ---------------- Profissional
class TestEspacoFuncoes:
    def test_owner_flow(self):
        t = _login_owner()
        me = _me(t)
        r = requests.get(f"{API}/espaco/funcoes", headers=H(t), timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert {"perfil", "plano", "casos", "sem_caso"} <= set(j)
        for k in ("nome", "status", "renova", "adicionais"):
            assert k in j["plano"]
        assert isinstance(j["plano"]["adicionais"], list)
        for c in j["casos"]:
            assert {"case_id", "titulo", "cliente", "funcoes", "sugestoes"} <= set(c)
        print("perfil", j["perfil"], "casos", len(j["casos"]), "adicionais", [a["chave"] for a in j["plano"]["adicionais"]])
        oid = me.get("office_id") or (db.office_members.find_one({"user_id": me["user_id"]}) or {}).get("office_id")
        if not oid:
            off = db.offices.find_one({"owner_id": me["user_id"]}) or db.offices.find_one({"owner_user_id": me["user_id"]})
            oid = (off or {}).get("office_id")
        if not oid:
            pytest.skip("office_id não encontrado")
        rid = _res_doc(me["user_id"], oid, "leitura-cnis")
        tokens = []
        try:
            j = requests.get(f"{API}/espaco/funcoes", headers=H(t), timeout=60).json()
            f = next(x for x in j["sem_caso"]["funcoes"] if x["slug"] == "leitura-cnis")
            res = next(x for x in f["resultados"] if x["id"] == rid)
            assert res["arquivo"] == f"/api/office/motores/resultado/{rid}/pdf"
            assert all(u["motivo"] and u["contratado"] for u in f["usar_em"])
            assert any(x["slug"] == "simulacao-aposentadoria" and x["porque"] for x in j["sem_caso"]["sugestoes"])
            p = requests.get(f"{BASE_URL}{res['arquivo']}?token={t}", timeout=60)
            assert p.status_code == 200 and p.content[:4] == b"%PDF"
            r = requests.post(f"{API}/espaco/funcoes/reenviar", headers=H(t), json={"tipo": "resultado", "id": rid}, timeout=30)
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "RE-01"
            r = requests.post(f"{API}/espaco/funcoes/reenviar", headers=H(t), json={"tipo": "resultado", "id": rid, "email": "teste+aposentei@inssfacil.com"}, timeout=60)
            assert r.status_code in (200, 422), r.text
            if r.status_code == 422:
                assert r.json()["detail"]["codigo"] == "RE-02"
                db.entregas_links.insert_one({"token": f"TEST_{rid}", "tipo": "resultado", "ref": rid, "filtro": {"office_id": oid}, "email": "x@y.co",
                                              "em": datetime.now(timezone.utc), "expira": datetime.now(timezone.utc) + timedelta(days=7), "aberturas": []})
            e = db.entregas_links.find_one({"ref": rid}, sort=[("em", -1)])
            tokens.append(e["token"])
            p = requests.get(f"{API}/entrega/{e['token']}", timeout=60)
            assert p.status_code == 200 and p.content[:4] == b"%PDF"
        finally:
            db.motor_resultados.delete_one({"rid": rid})
            if tokens:
                db.entregas_links.delete_many({"token": {"$in": tokens}})

    def test_consumer_espaco_funcoes_forbidden(self):
        t = _login_cliente()
        r = requests.get(f"{API}/espaco/funcoes", headers=H(t), timeout=30)
        assert r.status_code in (401, 403, 404), r.status_code
