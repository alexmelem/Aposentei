# Iter270: contribuições por guia (GPS) lançadas à mão (POST /api/simulacao/consumidor/guias) e erro 'sem saldo' do tempo especial.
# Requer a conta TEST criada por ui_setup_iter270.py (lê o último /tmp/iter270_*.json).
import glob
import json
import os
import subprocess

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
_f = sorted(glob.glob("/tmp/iter270_*.json"), key=os.path.getmtime)
if not _f:
    pytest.skip("rode ui_setup_iter270.py antes", allow_module_level=True)
ST = json.load(open(_f[-1]))
H = {"Authorization": f"Bearer {ST['tok']}"}
H2 = {"Authorization": f"Bearer {ST['tok2']}"}
U = f"{BASE_URL}/api/simulacao/consumidor/guias"
SETUP = "/app/backend/tests/ui_setup_iter270.py"


def _reset_leitura():
    DB.simulacoes.delete_many({"user_id": ST["uid"]})
    subprocess.run(["python3", SETUP, "leitura", ST["uid"]], check=True, capture_output=True)


def _rem(d):
    return {r["competencia"]: r for r in d["remuneracoes"]}


# Guias manuais: validação e pagamento
class TestGuiasValidacao:
    def test_402_sem_pagamento(self):
        r = requests.post(U, json={"de": "01/2021", "valor": 282.40}, headers=H2)
        assert r.status_code == 402

    def test_401_sem_token(self):
        r = requests.post(U, json={"de": "01/2021", "valor": 282.40})
        assert r.status_code in (401, 403)

    def test_sg01_ate_antes_de(self):
        r = requests.post(U, json={"de": "06/2021", "ate": "01/2021", "valor": 282.40}, headers=H)
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "SG-01"

    @pytest.mark.parametrize("body", [{"de": "13/2021", "valor": 10}, {"de": "1/2021", "valor": 10}, {"de": "01/2021", "valor": 0},
                                      {"de": "01/2021", "valor": 10, "tipo": "xx"}, {"de": "01/2021", "valor": -5}])
    def test_422_entrada_invalida(self, body):
        assert requests.post(U, json=body, headers=H).status_code == 422


# Guias manuais: cálculo do salário pela alíquota, período, CNIS e correção
class TestGuiasCalculo:
    def test_periodo_novo_1007_20pct(self):
        _reset_leitura()
        r = requests.post(U, json={"de": "01/2021", "ate": "06/2021", "valor": 282.40, "tipo": "pago", "codigo": "1007"}, headers=H)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["salario"] == 1412.0 and d["incluidos"] == 6 and d["ja_no_cnis"] == 0
        g = [v for v in d["vinculos"] if v.get("fonte") == "guia"]
        assert len(g) == 1 and g[0]["inicio"] == "2021-01-01" and g[0]["fim"] == "2021-06-30"
        assert g[0]["empregador"] == "Contribuições pagas por guia (GPS)"
        assert d["tc"] == 18  # 12 do CNIS + 6 por guia
        rm = _rem(d)
        assert all(rm[f"{m:02d}/2021"]["valor"] == 1412.0 and rm[f"{m:02d}/2021"].get("guia") for m in range(1, 7))
        assert "_id" not in d
        # persistência
        l = requests.get(f"{BASE_URL}/api/simulacao/consumidor/ultima", headers=H).json()["leitura"]
        assert l["tempo"]["cnis"]["tc"] == 18 and any(v.get("fonte") == "guia" for v in l["vinculos"])
        assert len(l["remuneracoes"]) == 18

    @pytest.mark.parametrize("cod,aliq", [("1406", 0.20), ("1163", 0.11), ("1473", 0.11), ("1929", 0.05), (None, 0.20), ("9999", 0.20)])
    def test_aliquotas(self, cod, aliq):
        _reset_leitura()
        r = requests.post(U, json={"de": "03/2022", "valor": 141.20, "tipo": "pago", "codigo": cod}, headers=H)
        assert r.status_code == 200, r.text
        assert r.json()["salario"] == round(141.20 / aliq, 2)

    def test_tipo_salario_usa_valor(self):
        _reset_leitura()
        d = requests.post(U, json={"de": "03/2022", "valor": 2500, "tipo": "salario", "codigo": "1929"}, headers=H).json()
        assert d["salario"] == 2500 and d["incluidos"] == 1

    def test_meses_no_cnis_nao_contam(self):
        _reset_leitura()
        d = requests.post(U, json={"de": "10/2020", "ate": "03/2021", "valor": 282.40, "codigo": "1007"}, headers=H).json()
        assert d["ja_no_cnis"] == 3 and d["incluidos"] == 3
        assert d["tc"] == 15
        rm = _rem(d)
        assert rm["10/2020"]["valor"] == 3000.0 and not rm["10/2020"].get("guia")  # valor do CNIS preservado
        g = [v for v in d["vinculos"] if v.get("fonte") == "guia"]
        assert len(g) == 1 and g[0]["inicio"] == "2021-01-01" and g[0]["fim"] == "2021-03-31"

    def test_relancar_corrige_valor_sem_duplicar(self):
        _reset_leitura()
        requests.post(U, json={"de": "01/2021", "ate": "03/2021", "valor": 282.40, "codigo": "1007"}, headers=H)
        d = requests.post(U, json={"de": "01/2021", "ate": "03/2021", "valor": 300, "tipo": "salario"}, headers=H).json()
        rm = _rem(d)
        assert rm["02/2021"]["valor"] == 300
        assert len([v for v in d["vinculos"] if v.get("fonte") == "guia"]) == 1
        assert d["tc"] == 15
        assert d["ja_no_cnis"] == 0

    def test_sem_leitura_anterior_upsert(self):
        DB.simulacoes.delete_many({"user_id": ST["uid"]})
        r = requests.post(U, json={"de": "11/2023", "ate": "02/2024", "valor": 1500, "tipo": "salario"}, headers=H)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["incluidos"] == 4 and d["tc"] == 4
        l = requests.get(f"{BASE_URL}/api/simulacao/consumidor/ultima", headers=H).json()["leitura"]
        assert l.get("manual") is True and l["tempo"]["cnis"]["tc"] == 4

    def test_sg02_mais_de_600_meses(self):
        r = requests.post(U, json={"de": "01/1970", "ate": "12/2025", "valor": 100, "tipo": "salario"}, headers=H)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "SG-02"


# Tempo especial: erro 'sem saldo' gravado no job aparece no GET
class TestTempoEspecialErro:
    def test_erro_sem_saldo_no_get(self):
        te = subprocess.run(["python3", SETUP, "te_erro", ST["uid"]], check=True, capture_output=True, text=True).stdout.strip()
        r = requests.get(f"{BASE_URL}/api/tempo-especial/consumidor/{te}", headers=H)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "erro" and "sem saldo" in d["erro"]
        u = requests.get(f"{BASE_URL}/api/tempo-especial/consumidor/ultimo", headers=H)
        assert u.status_code == 200
        assert "_id" not in d
