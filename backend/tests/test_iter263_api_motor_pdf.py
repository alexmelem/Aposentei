# Iter 263 API: motor requerimento-beneficio (consumidor) -> regras_analise, documentos_enviados e PDF no estilo novo
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')

DADOS = {"beneficio": "tempo", "nascimento": "10/04/1968", "sexo": "m", "media_atual": 3500, "tempo_anos": 31.4, "tempo_2019_anos": 24.5, "cliente": "TEST_Cliente"}


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code} {r.text[:200]}")
    tok = r.json().get("token") or r.json().get("access_token") or r.json().get("session_token")
    if tok:
        ses.headers["Authorization"] = f"Bearer {tok}"
    return ses


@pytest.fixture(scope="module")
def res(s):
    r = s.post(f"{BASE_URL}/api/motores/requerimento-beneficio", json={"dados": DADOS}, timeout=60)
    if r.status_code in (402, 403):
        pytest.skip(f"serviço não liberado para a conta: {r.status_code} {r.text[:200]}")
    assert r.status_code == 200, r.text[:400]
    return r.json()


class TestMotorConsumidor:
    def test_regras_analise(self, res):
        ra = res.get("regras_analise")
        assert ra and all({"regra", "cumpre", "quando", "itens", "falta", "media_texto"} <= set(x) for x in ra)
        assert any(i["rotulo"] == "Pontos (idade + tempo)" for x in ra for i in x["itens"])

    def test_documentos_enviados(self, res):
        de = res.get("documentos_enviados")
        assert de, "usuário tem CNIS/CTPS na pasta: documentos_enviados deveria vir"
        print("documentos_enviados:", de)
        assert not any("Já estão na pasta do cliente" in a["texto"] for a in res["achados"])  # aviso único, no bloco documentos_enviados

    def test_pdf(self, s, res):
        r = s.get(f"{BASE_URL}/api/motores/resultado/{res['rid']}/pdf", timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.headers["content-type"].startswith("application/pdf")
        assert r.content[:4] == b"%PDF" and len(r.content) > 3000

    def test_ultimo(self, s, res):
        r = s.get(f"{BASE_URL}/api/motores/requerimento-beneficio/ultimo", timeout=30)
        assert r.status_code == 200
        j = r.json()
        print("ultimo keys:", list(j)[:15])
