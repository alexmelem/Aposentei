"""Iter154: guias duplicadas, e-mail do código fala de senha/PIN, prazo de 30 dias da empresa (carta ao RH).
Só contas/dados TEST criados aqui (apagados por id). Rode com -n 0 (IA real na leitura das guias)."""
import asyncio
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: E402,F401  (/api/auth/signup -> criar-conta por CPF, igual à suíte do backend)
import test_iter153_carne_senha_entrega_rh as t153  # noqa: E402  (helpers: _pdf, _png_guia, cpf_valido)

BASE, DB, SUF = t153.BASE, t153.DB, uuid.uuid4().hex[:6]
C = {"users": [], "pedidos": [], "docs": [], "ppp": [], "entregas": []}
E = {}
LOOP = asyncio.new_event_loop()  # motor fica preso ao primeiro loop


def conta(nome):
    cpf = t153.cpf_valido()
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it154_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It154 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    DB.users.update_one({"user_id": j["user"]["user_id"]}, {"$set": {"cpf": cpf}})
    return {"uid": j["user"]["user_id"], "cpf": cpf, "email": f"test_it154_{nome}_{SUF}@exemplo.com", "h": {"Authorization": f"Bearer {j['session_token']}"}}


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["a"], E["b"] = conta("a"), conta("b")
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": C["docs"]}})
    DB.ppp_analyses.delete_many({"ppp_id": {"$in": C["ppp"]}})
    DB.cartas_entregas.delete_many({"entrega_id": {"$in": C["entregas"]}})
    for uid in C["users"]:
        for col in ("pin_reset_codes", "notifications", "simulacoes"):
            DB[col].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- Guias duplicadas (unidade)
def test_guias_duplicadas_unidade():
    import server
    g = lambda c, d, v=264.0, cod="1007": {"competencia": c, "data_pagamento": d, "valor": v, "codigo_pagamento": cod, "autenticacao": True}
    guias = [g("04/2022", "15/05/2022"), g("04/2022", "20/05/2022", 300.0), g("05/2022", "15/06/2022"), g("05/2022", "15/06/2022"),
             g("6/2022", "15/07/2022"), g("06/2022", "15/07/2022", cod="1163"), g("07/2022", "15/08/2022"),
             {"competencia": "07/2022", "data_pagamento": "", "valor": 264.0, "codigo_pagamento": "1007", "autenticacao": False}]
    out = server._guias_fora_do_cnis(guias, [])
    print(out["duplicadas"])
    assert out["duplicadas"] == [{"competencia": "04/2022", "vezes": 2, "a_devolver": 264.0}, {"competencia": "06/2022", "vezes": 2, "a_devolver": 264.0}]
    assert out["sem_pagamento"] == 1


def test_guias_duplicadas_valor_texto_nao_quebra():
    """A IA às vezes devolve valor como texto ('R$ 264,00'): não pode virar erro 500."""
    import server
    guias = [{"competencia": "04/2022", "data_pagamento": "15/05/2022", "valor": "R$ 264,00", "codigo_pagamento": "1007"},
             {"competencia": "04/2022", "data_pagamento": "20/05/2022", "valor": 264.0, "codigo_pagamento": "1007"}]
    try:
        server._guias_fora_do_cnis(guias, [])
    except (ValueError, TypeError) as e:
        pytest.fail(f"_guias_duplicadas quebra com valor em texto: {e!r}")


# ---- E-mail do código: senha x PIN
def _pedir(cpf, para):
    import server
    enviados = []

    async def fake(**kw):
        enviados.append(kw)
        return "TEST"
    orig = server.send_email
    server.send_email = fake
    try:
        kw = {"cpf": cpf} if para is None else {"cpf": cpf, "para": para}
        r = LOOP.run_until_complete(server.pin_reset_pedir(server.PinPedirIn(**kw)))
    finally:
        server.send_email = orig
    return r, enviados


def test_email_para_senha():
    DB.pin_reset_codes.delete_many({"user_id": E["a"]["uid"]})
    r, env = _pedir(E["a"]["cpf"], "senha")
    assert r == {"ok": True} and len(env) == 1, env
    assert env[0]["subject"] == "Seu código para redefinir a senha — Aposentei!", env[0]["subject"]
    assert "redefinir a senha" in env[0]["html"] and "PIN" not in env[0]["html"] and env[0]["to"] == E["a"]["email"]


def test_email_padrao_pin():
    DB.pin_reset_codes.delete_many({"user_id": E["a"]["uid"]})
    r, env = _pedir(E["a"]["cpf"], None)
    assert len(env) == 1 and env[0]["subject"] == "Seu código para redefinir o PIN — Aposentei!", env
    assert "PIN" in env[0]["html"]
    DB.pin_reset_codes.delete_many({"user_id": E["a"]["uid"]})
    r, env = _pedir(E["a"]["cpf"], "pin")
    assert len(env) == 1 and "o PIN" in env[0]["subject"]
    DB.pin_reset_codes.delete_many({"user_id": E["a"]["uid"]})


def test_pedir_para_invalido_422():
    r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": "00000000000", "para": "outro"}, timeout=30)
    assert r.status_code == 422, r.text


def test_pedir_para_senha_http_200_cpf_inexistente():
    r = requests.post(f"{BASE}/auth/pin/redefinir/pedir", json={"cpf": "00000000191", "para": "senha"}, timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}, r.text


# ---- Prazo de 30 dias
def _entrega(uid, ppp, dias, **extra):
    eid = f"ce_test{uuid.uuid4().hex[:10]}"
    C["entregas"].append(eid)
    d = {"entrega_id": eid, "user_id": uid, "ppp_id": ppp, "para": f"test_rh_{SUF}@exemplo.com", "empresa": "TEST", "email_id": "TEST", "sha256": "x",
         "enviado_em": datetime.now(timezone.utc) - timedelta(days=dias), "aberturas": [], "respondida_em": None, "aviso_prazo_em": None}
    d.update(extra)
    DB.cartas_entregas.insert_one(d)
    return eid


def _rodar_aviso():
    """Roda server._entregas_sem_resposta só sobre as entregas TEST deste arquivo (não mexe nas dos usuários reais)."""
    import server
    ids = list(C["entregas"])
    real = server.db

    class Coll:
        def __init__(self, c):
            self.c = c

        def find(self, q, *a, **k):
            return self.c.find({**q, "entrega_id": {"$in": ids}}, *a, **k)

        def __getattr__(self, n):
            return getattr(self.c, n)

    class Db:
        def __getattr__(self, n):
            return Coll(real[n]) if n == "cartas_entregas" else getattr(real, n)

        def __getitem__(self, n):
            return real[n]
    server.db = Db()
    try:
        LOOP.run_until_complete(server._entregas_sem_resposta())
    finally:
        server.db = real


def test_prazo_aviso_uma_vez():
    ppp = f"ppp_test{uuid.uuid4().hex[:8]}"
    C["ppp"].append(ppp)
    E["ppp"] = ppp
    E["velha"] = _entrega(E["a"]["uid"], ppp, 31)
    E["nova"] = _entrega(E["a"]["uid"], ppp, 5)
    E["resp"] = _entrega(E["a"]["uid"], ppp, 40, respondida_em=datetime.now(timezone.utc) - timedelta(days=2))
    E["antiga_sem_campos"] = _entrega(E["a"]["uid"], ppp, 35)
    DB.cartas_entregas.update_one({"entrega_id": E["antiga_sem_campos"]}, {"$unset": {"respondida_em": "", "aviso_prazo_em": ""}})  # entrega da iter153 sem os campos novos
    _rodar_aviso()
    _rodar_aviso()
    n = list(DB.notifications.find({"user_id": E["a"]["uid"], "kind": "prazo"}, {"_id": 0}))
    print(n)
    assert len(n) == 2, n
    assert all("30 dias" in x["title"] and "Próximo passo" in x["body"] for x in n)
    assert DB.cartas_entregas.find_one({"entrega_id": E["velha"]})["aviso_prazo_em"]
    assert DB.cartas_entregas.find_one({"entrega_id": E["nova"]})["aviso_prazo_em"] is None
    assert DB.cartas_entregas.find_one({"entrega_id": E["resp"]})["aviso_prazo_em"] is None


def test_lista_entregas_campos():
    r = requests.get(f"{BASE}/ppp/carta-correcao/entregas", params={"ppp_id": E["ppp"]}, headers=E["a"]["h"], timeout=30)
    assert r.status_code == 200, r.text
    m = {x["entrega_id"]: x for x in r.json()}
    v, n, rs = m[E["velha"]], m[E["nova"]], m[E["resp"]]
    assert v["vencido"] is True and v["respondida"] is False and len(v["proximos"]) == 3
    assert n["vencido"] is False and n["prazo_ate"][:10] == (datetime.now(timezone.utc) + timedelta(days=25)).date().isoformat()
    assert rs["respondida"] is True and rs["vencido"] is False
    assert m[E["antiga_sem_campos"]]["vencido"] is True


def test_respondida_404_outro_usuario_e_marca():
    r = requests.post(f"{BASE}/ppp/carta-correcao/entregas/{E['velha']}/respondida", headers=E["b"]["h"], timeout=30)
    assert r.status_code == 404, r.text
    assert DB.cartas_entregas.find_one({"entrega_id": E["velha"]})["respondida_em"] is None
    r = requests.post(f"{BASE}/ppp/carta-correcao/entregas/ce_naoexiste/respondida", headers=E["a"]["h"], timeout=30)
    assert r.status_code == 404
    r = requests.post(f"{BASE}/ppp/carta-correcao/entregas/{E['velha']}/respondida", headers=E["a"]["h"], timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}
    x = [e for e in requests.get(f"{BASE}/ppp/carta-correcao/entregas", params={"ppp_id": E["ppp"]}, headers=E["a"]["h"], timeout=30).json() if e["entrega_id"] == E["velha"]][0]
    assert x["respondida"] is True and x["vencido"] is False
    r = requests.post(f"{BASE}/ppp/carta-correcao/entregas/{E['velha']}/respondida", timeout=30)
    assert r.status_code == 401


# ---- Guias duplicadas (IA real, ponta a ponta)
def test_documentos_guias_duplicadas_ia():
    import io
    c = E["b"]
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": c["uid"], "slug": "simulacao-beneficio", "nome": "TEST simulacao", "centavos": 100,
                                   "forma": "PIX", "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    C["pedidos"].append(pid)
    rem = [f"{m:02d}/2019   2.500,00" for m in range(1, 13)]
    cnis = t153._pdf(["CADASTRO NACIONAL DE INFORMAÇÕES SOCIAIS - CNIS", "Extrato Previdenciário", "Nome: MARIA TEST IT154   Nascimento: 10/05/1970   Sexo: Feminino",
                      "Seq 1  Empregador: ACME COMERCIO LTDA  CNPJ 12.345.678/0001-90", "Data Início: 01/01/2019   Data Fim: 31/12/2019   Última Remuneração: 12/2019",
                      "Remunerações (competência  salário de contribuição):"] + rem + ["Não há outros vínculos ou contribuições registrados neste extrato."])
    up = lambda n, d, m, k: C["docs"].append(requests.post(f"{BASE}/upload", files={"file": (n, d, m)}, data={"kind": k}, headers=c["h"], timeout=60).json()["doc_id"])
    up("cnis.pdf", cnis, "application/pdf", "cnis")

    def png(comp, pago):
        b = io.BytesIO()
        t153._png_guia(comp, pago).save(b, "PNG")
        return b.getvalue()
    up("guia_a.png", png("04/2022", "15/05/2022"), "image/png", "guia_inss")
    up("guia_b.png", png("04/2022", "20/05/2022"), "image/png", "guia_inss")  # outra guia, mesma competência
    mesma = png("05/2022", "15/06/2022")
    up("guia_c1.png", mesma, "image/png", "guia_inss")
    up("guia_c2.png", mesma, "image/png", "guia_inss")  # mesma guia enviada duas vezes
    t0 = time.time()
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=c["h"], timeout=280)
    print("leitura em", round(time.time() - t0, 1), "s")
    assert r.status_code == 200, r.text
    g = r.json()["guias"]
    print("guias:", g)
    assert g["lidas"] == 4, g
    assert g["duplicadas"] == [{"competencia": "04/2022", "vezes": 2, "a_devolver": 264.0}], g
