"""TAC-01 a TAC-15 do acesso sem senha (Textos de Erro do Acesso v1.0). Usa contatos de teste e limpa o que criou."""
import hashlib
import os
import time
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
import acesso as ac  # noqa: E402

BASE = "http://localhost:8001/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PEPPER = hashlib.sha256(f"acesso:{os.environ['JWT_SECRET']}".encode()).hexdigest()
RUN = str(int(time.time()))[-6:]
EXISTE = "teste@inssfacil.com"


def ck(v):
    return ac.chave_contato(PEPPER, v)


def novo_email(tag):
    return f"tac{tag}{RUN}@example.com"


def limpar(*valores):
    for v in valores:
        k = ck(v)
        for c in ("acesso_pedidos", "acesso_codigos", "acesso_bloqueios", "acesso_log"):
            DB[c].delete_many({"ck": k})


def plantar(valor, codigo="123456", minutos=10):
    """Insere um código conhecido (o real só existe na mensagem enviada)."""
    t = datetime.now(timezone.utc)
    DB.acesso_codigos.update_many({"ck": ck(valor), "usado": False}, {"$set": {"usado": True}})
    DB.acesso_codigos.insert_one({"ck": ck(valor), "tipo": "email", "sal": "s1", "resumo": ac.resumo(PEPPER, "s1", valor, codigo), "tentativas": 0,
                                  "usado": False, "cancelado": False, "criado": t, "expira": t + timedelta(minutes=minutos)})


def confirmar(contato, codigo, dev="dev-tac"):
    return requests.post(f"{BASE}/auth/codigo/confirmar", json={"contato": contato, "codigo": codigo, "dispositivo": dev}, timeout=30)


def solicitar(contato, dev="dev-tac"):
    t0 = time.monotonic()
    r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": contato, "dispositivo": dev}, timeout=30)
    return r, time.monotonic() - t0


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    limpar(EXISTE, *[novo_email(t) for t in ("a", "b", "c", "d", "e", "f", "g")], "5591900000001", "5591900000002")
    DB.users.delete_many({"email": {"$regex": f"^tac.*{RUN}@example.com$"}})
    DB.acesso_pedidos.delete_many({"dev": {"$regex": "^dev-tac"}})


def test_tac01_02_paridade_resposta_e_tempo():
    # WhatsApp sem provedor: mesmo caminho para número com e sem conta
    limpar("5591900000001", "5591900000002")
    r1, t1 = solicitar("(91) 90000-0001", "dev-tac-p1")
    r2, t2 = solicitar("(91) 90000-0002", "dev-tac-p2")
    assert r1.status_code == r2.status_code
    assert set(r1.json()) == set(r2.json()) and r1.json()["estado"] == r2.json()["estado"]
    assert sorted(k.lower() for k in r1.headers if k.lower() not in ("date", "content-length")) == sorted(k.lower() for k in r2.headers if k.lower() not in ("date", "content-length"))
    assert abs(t1 - t2) < 0.5 and min(t1, t2) >= ac.TEMPO_MINIMO - 0.05


def test_tac03_registro_para_contato_sem_conta():
    v = "5591900000002"
    assert DB.acesso_pedidos.count_documents({"ck": ck(v)}) >= 1
    assert DB.acesso_log.count_documents({"ck": ck(v)}) >= 1


def test_tac04_05_cinco_erros_cancelam_e_sexta_recusa():
    v = novo_email("a"); limpar(v); plantar(v)
    for i in range(4):
        r = confirmar(v, "000000")
        assert r.status_code == 400 and r.json() == {"estado": "codigo_incorreto", "restantes": 4 - i}
    r = confirmar(v, "000000")
    assert r.status_code == 429 and r.json()["estado"] == "tentativas_excessivas"
    r = confirmar(v, "123456")  # sexta, mesmo com o código certo
    assert r.status_code == 429 and r.json()["estado"] == "tentativas_excessivas" and r.json()["minutos"] <= 15
    assert DB.users.count_documents({"email": v}) == 0


def test_tac06_quarto_pedido_na_hora():
    v = "5591900000001"; limpar(v)
    for _ in range(3):
        DB.acesso_pedidos.insert_one({"ck": ck(v), "dev": "dev-tac-h", "ip": "x", "at": datetime.now(timezone.utc)})
    r, _ = solicitar(v, "dev-tac-h2")
    assert r.status_code == 429 and r.json()["estado"] == "reenvio_bloqueado" and 1 <= r.json()["minutos"] <= 60


def test_tac07_decimo_primeiro_no_dia_por_dispositivo():
    v = novo_email("b"); limpar(v)
    for _ in range(10):
        DB.acesso_pedidos.insert_one({"ck": "outro", "dev": "dev-tac-dia", "ip": "y", "at": datetime.now(timezone.utc)})
    r, _ = solicitar(v, "dev-tac-dia")
    assert r.status_code == 429 and r.json()["estado"] == "reenvio_bloqueado"
    assert DB.acesso_log.count_documents({"ck": ck(v), "resultado": "limite_diario_dispositivo"}) == 1


def test_tac08_reuso_e_tac15_sessao():
    v = novo_email("c"); limpar(v); plantar(v)
    r = confirmar(v, "123456")
    assert r.status_code == 200 and r.json()["novo"] is True and r.json()["user"]["email"] == v
    tok = r.json()["session_token"]
    r2 = confirmar(v, "123456")
    assert r2.status_code == 400 and r2.json()["estado"] == "codigo_expirado"
    h = {"Authorization": f"Bearer {tok}"}
    s = requests.get(f"{BASE}/auth/sessoes", headers=h, timeout=30).json()
    assert len(s) == 1 and s[0]["atual"] and s[0]["dispositivo"] == "dev-tac"
    assert requests.get(f"{BASE}/auth/me", headers=h, timeout=30).status_code == 200
    assert requests.post(f"{BASE}/auth/sessoes/{s[0]['sid']}/encerrar", headers=h, timeout=30).status_code == 200
    assert requests.get(f"{BASE}/auth/me", headers=h, timeout=30).status_code == 401
    ses = DB.acesso_sessoes.find_one({"sid": s[0]["sid"]})
    assert 29 <= (ses["expira"] - ses["criada"]).days <= 30


def test_tac09_novo_codigo_invalida_anterior():
    v = novo_email("d"); limpar(v); plantar(v, "111111"); plantar(v, "222222")
    r = confirmar(v, "111111")
    assert r.status_code == 400 and r.json()["estado"] == "codigo_incorreto"


def test_tac10_expira_em_dez_minutos():
    v = novo_email("e"); limpar(v); plantar(v, minutos=-1)
    r = confirmar(v, "123456")
    assert r.status_code == 400 and r.json()["estado"] == "codigo_expirado" and "@example.com" in r.json()["destino"]


def test_tac11_expressoes_proibidas_e_identificador_fora_da_api():
    v = novo_email("f"); limpar(v); plantar(v)
    textos = [confirmar(v, "000000").text, confirmar("x", "1").text, solicitar("abc")[0].text, confirmar(novo_email("g"), "123456").text]
    for t in textos:
        assert not any(p in t.lower() for p in ac.PROIBIDAS) and "ERR-ACESSO" not in t


def test_tac13_falha_do_provedor():
    r, _ = solicitar("(91) 90000-0002", "dev-tac-f")
    assert r.status_code in (409, 429) and r.json()["estado"] in ("falha_no_envio", "reenvio_bloqueado")


def test_tac14_codigo_nunca_em_log():
    assert DB.acesso_log.count_documents({"$or": [{"codigo": {"$exists": True}}, {"resultado": {"$regex": r"\d{6}"}}]}) == 0
    assert DB.acesso_codigos.count_documents({"codigo": {"$exists": True}}) == 0


def test_tac06b_contato_invalido():
    r, _ = solicitar("joao@")
    assert r.status_code == 400 and r.json() == {"estado": "contato_invalido"}
