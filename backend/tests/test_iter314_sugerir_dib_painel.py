"""Iter314: GET /api/creditos/painel, POST /api/motores/{slug}/sugerir (auto: multa 75% + juros Selic; médias dos Salários), PUT /api/casos/meu-caso/salarios/dib (correção INPC/IGP-DI)."""
import json
import os
import random

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OUT = "/tmp/ui314.json"
U = f"{BASE}/casos/meu-caso"


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


@pytest.fixture(scope="module")
def cli():
    """Consumidor TEST_ novo (fica em /tmp/ui314.json para a UI; limpeza no fim da iteração)."""
    c = _cpf()
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_ Iter314", "pin": "4826", "aceite": True}, timeout=30)
    j = r.json()
    tok = j.get("token") or j.get("session_token")
    if not tok:
        pytest.skip(f"criar conta falhou {r.status_code} {r.text[:200]}")
    uid = (j.get("user") or {}).get("user_id") or j.get("user_id")
    json.dump({"cpf": c, "user_id": uid, "token": tok}, open(OUT, "w"))
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {tok}"
    yield s
    if os.environ.get("KEEP_TEST_USER") != "1" and uid:  # limpeza do consumidor TEST_ criado aqui (por id)
        for c in ("casos_salarios", "casos_periodos", "casos_trilhas"):
            db[c].delete_many({"chave": f"u:{uid}"})
        for c in ("user_sessions", "acesso_sessoes", "consentimentos"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": "TEST_ Iter314"})


@pytest.fixture(scope="module")
def owner():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    tok = r.json().get("token") or r.json().get("session_token")
    if not tok:
        pytest.skip(f"login dono falhou {r.status_code}")
    s.headers["Authorization"] = f"Bearer {tok}"
    return s


# --- creditos/painel
class TestPainel:
    def test_consumidor(self, cli):
        r = cli.get(f"{BASE}/creditos/painel", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["origem"] == "conta" and isinstance(d["saldo_creditos"], int)

    def test_sem_login(self):
        assert requests.get(f"{BASE}/creditos/painel", timeout=30).status_code == 401

    def test_espaco_ativo(self, owner):
        u = db.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1})
        m = db.office_members.find_one({"user_id": u["user_id"]}, {"_id": 0, "office_id": 1}) if u else None
        if not m:
            pytest.skip("dono sem office_members")
        r = owner.post(f"{BASE}/espacos/ativo", json={"office_id": m["office_id"]}, timeout=30)
        assert r.status_code == 200, r.text
        d = owner.get(f"{BASE}/creditos/painel", timeout=30).json()
        print(d)
        assert d["origem"] == "espaco" and isinstance(d["saldo_creditos"], int)


def _n(v):
    return float(str(v).replace(".", "").replace(",", ".")) if "," in str(v) else float(v)


# --- motores/{slug}/sugerir (auto de infração)
class TestSugerirAuto:
    def test_multa_juros(self, cli):
        r = cli.post(f"{BASE}/motores/mapa-auto-infracao/sugerir", json={"dados": {"valor_principal": "10000", "tipo_multa": "oficio", "competencia_final": "03/2024", "data_ciencia": "10/12/2026"}}, timeout=40)
        assert r.status_code == 200, r.text
        d = r.json()
        print(json.dumps(d, ensure_ascii=False))
        assert _n(d["valores"]["multa"]) == 7500
        j = _n(d["valores"]["juros"])
        assert 2500 <= j <= 3800, j
        assert "Selic" in d["fontes"]["juros"] and "75%" in d["fontes"]["multa"]
        assert "Lei 9.430/1996, art. 61" in d["fontes"]["juros"]

    def test_isolada_sem_multa(self, cli):
        d = cli.post(f"{BASE}/motores/mapa-auto-infracao/sugerir", json={"dados": {"valor_principal": "10000", "tipo_multa": "isolada", "competencia_final": "03/2024", "data_ciencia": "10/12/2026"}}, timeout=40).json()
        assert "multa" not in d["valores"] and "juros" in d["valores"]

    def test_sem_datas_so_multa(self, cli):
        d = cli.post(f"{BASE}/motores/mapa-auto-infracao/sugerir", json={"dados": {"valor_principal": "1.000,00"}}, timeout=40).json()
        assert _n(d["valores"]["multa"]) == 750 and "juros" not in d["valores"]

    def test_slug_inexistente(self, cli):
        assert cli.post(f"{BASE}/motores/nao-existe/sugerir", json={"dados": {}}, timeout=30).status_code == 404

    def test_sem_login(self):
        assert requests.post(f"{BASE}/motores/mapa-auto-infracao/sugerir", json={"dados": {}}, timeout=30).status_code == 401


# --- salários + DIB + sugerir médias
class TestSalariosDib:
    def test_fluxo(self, cli):
        itens = [{"sid": "t1", "competencia": "01/2010", "valor": 1000, "empresa": "TEST_Alfa"},
                 {"sid": "t2", "competencia": "06/2000", "valor": 800, "empresa": "TEST_Alfa"},
                 {"sid": "t3", "competencia": "03/2024", "valor": 3000, "empresa": "TEST_Alfa"}]
        r = cli.put(f"{U}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=30)
        assert r.status_code == 200, r.text
        nominal = r.json()["resumo"]["media"]
        # sugerir sem DIB: médias nominais
        s0 = cli.post(f"{BASE}/motores/requerimento-beneficio/sugerir", json={"dados": {}}, timeout=40).json()
        print("sem dib", s0)
        assert "media_atual" in s0["valores"] and "sem correção" in s0["fontes"]["media_atual"]
        # DIB
        r = cli.put(f"{U}/salarios/dib", json={"dib": "2026-12-01"}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        c = d["correcao"]
        lin = {x["competencia"]: x for x in c["linhas"]}
        print(json.dumps({k: v for k, v in c.items() if k != "linhas"}, ensure_ascii=False), lin)
        assert d["dib"] == "2026-12-01"
        assert 2.3 <= lin["01/2010"]["fator"] <= 2.8, lin["01/2010"]
        assert lin["06/2000"]["fator"] > lin["01/2010"]["fator"]
        assert c["media"] > nominal
        # persistência
        g = cli.get(f"{U}/salarios", timeout=30).json()
        assert g["dib"] == "2026-12-01" and g["correcao"]["media"] == c["media"]
        # sugerir com DIB: média corrigida
        s1 = cli.post(f"{BASE}/motores/requerimento-beneficio/sugerir", json={"dados": {}}, timeout=40).json()
        print("com dib", s1)
        assert _n(s1["valores"]["media_atual"]) == pytest.approx(c["media_100"], abs=0.01)
        assert "corrigida" in s1["fontes"]["media_atual"]
        # PDF
        lk = cli.post(f"{U}/salarios/relatorio-link", timeout=30).json()["url"]
        p = requests.get(f"{BASE[:-4]}{lk}", timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        import io
        from pypdf import PdfReader
        txt = " ".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages)
        print(txt[:1500]); assert "corrigida até a dib" in txt.lower() and "01/12/2026" in txt
        # salvar salários mantém DIB
        cli.put(f"{U}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=30)
        assert cli.get(f"{U}/salarios", timeout=30).json()["dib"] == "2026-12-01"
        # inexistente
        e = cli.put(f"{U}/salarios/dib", json={"dib": "2026-02-30"}, timeout=30)
        assert e.status_code == 422 and e.json()["detail"]["codigo"] == "SC-07"
        # formato inválido
        assert cli.put(f"{U}/salarios/dib", json={"dib": "01/12/2026"}, timeout=30).status_code == 422
        # apagar volta ao nominal
        z = cli.put(f"{U}/salarios/dib", json={"dib": ""}, timeout=30).json()
        assert z["dib"] == "" and z["correcao"] is None and z["resumo"]["media"] == nominal
