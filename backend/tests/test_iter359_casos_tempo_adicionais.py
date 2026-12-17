# Iter359: Fase 2 (Casos por cliente), Fase 3 (idade exata no Tempo) e Adicionais avulsos (todos os perfis).
# Usa o setup /tmp/iter336.json (python ui_setup_iter336_apoio.py setup). Não cria pagamento real (só folha/peça sem assinatura → *_exige_recorrente).
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {ST['owner']['token']}"}
HA = {"Authorization": f"Bearer {ST['apoio']['token']}"}


def _mk_owner(kind):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i359{kind[:3]}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i359 {kind}", "role": "patient", "created_at": now,
                         "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i359 {kind}", "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    return uid, h, r.json()["office_id"]


@pytest.fixture(scope="module")
def outros_perfis():
    made = [_mk_owner(k) for k in ("contabil", "empresa")]
    yield made
    for uid, _, oid in made:
        for c in ("office_members", "subscriptions", "billing_orders", "case_events"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i359"}})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_i359"}})


@pytest.fixture(scope="module")
def caso():
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i359 Cliente"}, timeout=30).json()["client_id"]
    r = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i359 Aposentadoria"}, timeout=30)
    assert r.status_code == 200, r.text
    return {"client_id": cli, "case_id": r.json()["case_id"]}


# Adicionais: lista com preço/situação/obs
class TestAdicionais:
    def test_lista(self):
        r = requests.get(f"{API}/office/adicionais", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        it = {x["chave"]: x for x in d["itens"]}
        assert set(it) == {"ia", "folha", "peca", "marca_propria", "assento"}
        for x in it.values():
            assert isinstance(x["preco"], (int, float)) and x["preco"] > 0
            assert {"ativo", "precisa_assinatura", "obs", "nome", "descricao"} <= set(x)
        assert d["assinatura_ativa"] is False
        assert it["folha"]["precisa_assinatura"] and it["peca"]["precisa_assinatura"] and it["ia"]["precisa_assinatura"]
        assert not it["marca_propria"]["precisa_assinatura"] and not it["assento"]["precisa_assinatura"]
        assert it["peca"]["obs"] and "OAB" in it["peca"]["obs"]

    def test_sem_auth(self):
        assert requests.get(f"{API}/office/adicionais", timeout=30).status_code in (401, 403)

    def test_outros_perfis_lista(self, outros_perfis):
        for _, h, _ in outros_perfis:
            r = requests.get(f"{API}/office/adicionais", headers=h, timeout=30)
            assert r.status_code == 200 and len(r.json()["itens"]) == 5

    @pytest.mark.parametrize("campo", ["folha", "peca"])
    def test_order_todos_perfis(self, campo, outros_perfis):
        hs = [H] + [h for _, h, _ in outros_perfis]
        for h in hs:
            r = requests.post(f"{API}/office/billing/orders", headers=h, json={campo: True, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
            assert "folha_so_contador_empresa" not in r.text and "peca_so_juridico" not in r.text, r.text
            assert r.status_code == 400 and f"{campo}_exige_recorrente" in r.text, r.text

    def test_order_apoio_nao_pode(self):
        r = requests.post(f"{API}/office/billing/orders", headers=HA, json={"folha": True, "periodicidade": "mensal"}, timeout=30)
        assert r.status_code in (401, 403), r.text


# Casos por cliente + integridade
class TestCasos:
    def test_caso_listado_do_cliente(self, caso):
        r = requests.get(f"{API}/office/cases", headers=H, timeout=30)
        assert r.status_code == 200
        lst = r.json() if isinstance(r.json(), list) else r.json().get("cases") or r.json().get("items")
        c = next(x for x in lst if x["case_id"] == caso["case_id"])
        assert c["client_id"] == caso["client_id"] and c["title"] == "TEST_i359 Aposentadoria"


# Tempo: idade exata + painel
class TestIdade:
    def test_idade_exata(self, caso):
        hoje = date.today()
        nb = date(hoje.year - 60, 1, 10)
        r = requests.put(f"{API}/casos/{caso['case_id']}/periodos", headers=H, json={"nascimento": nb.isoformat(), "sexo": "M", "periodos": [
            {"pid": "TEST_p1", "empresa": "TEST_Emp", "inicio": "2000-01-01", "fim": "2010-12-31", "tipo": "comum"}]}, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/casos/{caso['case_id']}/periodos", headers=H, timeout=30).json()
        idade = g["resumo"]["idade"]
        assert idade["anos"] == 60 and idade["necessario"] == 65
        assert idade["texto"].startswith("60 anos,") and "mes" in idade["texto"] and "dia" in idade["texto"]
        assert idade["data_atinge"] == nb.replace(year=nb.year + 65).strftime("%d/%m/%Y")
        assert idade["falta_texto"].startswith("4 anos,"), idade
        assert idade["atingido"] is False

    def test_painel_sem_salarios(self, caso):
        r = requests.get(f"{API}/casos/{caso['case_id']}/painel", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert "pendencias" in p and isinstance(p["pendencias"], list)
        assert not (p.get("salarios") or {}).get("competencias")
