"""Iter203: retest pacote do escritório (preço fixo 49,90/99,80/199,60 em Intermediário/Pró), grupos renomeados no catálogo do consumidor,
acompanhamento-caso dentro da assinatura (creditos_ia 0, sem mensalidade, pedido avulso 409) e PDF do resultado no novo modelo (consumidor e escritório com marca)."""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
load_dotenv('/app/frontend/.env')
import iter169_seed as seed  # noqa: E402

UTC = timezone.utc
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
T = 90
PLAN = {"cliente": "TEST_ Iter203 Cliente", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim", "socio_sem_inss": "nao"}


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def _pdf_text(b: bytes) -> str:
    from io import BytesIO
    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(BytesIO(b)).pages)


# ---------------- escritório: pacote com preço fixo (Intermediário e Pró)
def _office(plano, marca=False):
    uid, tok = seed.criar_usuario(f"TEST_ Iter203 {plano}")
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter203 {plano}", "kind": "escritorio"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$unset": {"cpf": ""}})  # sem CPF: nada vai para o Asaas
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": plano, "marca_propria": marca,
                                                                    "periodicidade": "mensal", "pago_ate": datetime.now(UTC) + timedelta(days=20), "bloqueado": False}}, upsert=True)
    return uid, tok, oid


@pytest.fixture(scope="module")
def offices():
    made = {p: _office(p, marca=(p == "ilim_escritorio_pro")) for p in ("ilim_escritorio_inter", "ilim_escritorio_pro")}
    yield made
    for uid, _, oid in made.values():
        seed.db.billing_orders.delete_many({"office_id": oid})
        seed.db.motor_resultados.delete_many({"office_id": oid})
        seed.db.office_ai_history.delete_many({"office_id": oid})
        seed.apagar(uid, [oid])


@pytest.mark.parametrize("plano", ["ilim_escritorio_inter", "ilim_escritorio_pro"])
@pytest.mark.parametrize("n,valor", [(5, 49.9), (10, 99.8), (20, 199.6)])
def test_office_pacote_preco_fixo(offices, plano, n, valor):
    _, tok, _ = offices[plano]
    r = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": n}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text[:300]
    o = r.json()
    it = next(i for i in o["itens"] if i["tipo"] == "pacote_usos")
    assert it["valor"] == valor and it["usos"] == n and o["total"] == valor, (plano, n, it, o["total"])


def test_office_pacote_invalido(offices):
    _, tok, _ = offices["ilim_escritorio_inter"]
    r = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 7}, headers=H(tok), timeout=T)
    assert r.status_code == 400 and r.json()["detail"] == "pacote_usos_invalido"


def test_office_pdf_marca_propria(offices):
    _, tok, oid = offices["ilim_escritorio_pro"]
    r = requests.post(f"{API}/office/motores/planejamento-empresario", json={"dados": PLAN}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text[:300]
    rid = r.json()["rid"]
    p = requests.get(f"{API}/office/motores/resultado/{rid}/pdf", headers=H(tok), timeout=T)
    assert p.status_code == 200 and p.content[:4] == b"%PDF", p.status_code
    txt = _pdf_text(p.content)
    assert "Relatório para o cliente" in txt and "RESUMO DO RESULTADO" in txt, txt[:400]
    assert "TEST_ Iter203 ilim_escritorio_pro" in txt, "nome do escritório (marca própria) deve sair no PDF"


# ---------------- catálogo do consumidor: grupos renomeados, acompanhamento na assinatura
def test_grupos_renomeados():
    j = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=T).json()
    atos = {i.get("ato") for i in j["itens"]}
    assert "Projetar o resultado" not in atos and "Agir" not in atos, atos
    assert {"Planejar a aposentadoria", "Pedir e recorrer"} <= atos, atos


def test_acompanhamento_na_assinatura():
    j = requests.get(f"{API}/catalogo", params={"perfil": "consumidor"}, timeout=T).json()
    it = next(i for i in j["itens"] if i["slug"] == "acompanhamento-caso")
    assert it["modelo"] == "avulso" and it["creditos_ia"] == 0, it
    assert not it.get("preco_mensal_centavos") and not it.get("preco_anual_centavos"), it


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"login cliente falhou {r.status_code}")
    return r.json()["session_token"]


def test_acompanhamento_pedido_avulso_409(cli):
    r = requests.post(f"{API}/servicos/acompanhamento-caso/pedido", json={"forma": "PIX"}, headers=H(cli), timeout=T)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SV-02", r.text[:300]


# ---------------- PDF do consumidor no novo modelo
@pytest.fixture(scope="module")
def cli_pago(cli):
    uid = seed.db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    pid = f"sp_TEST203_{uuid.uuid4().hex[:6]}"
    seed.db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "planejamento-empresario", "nome": "TEST_ planejamento", "centavos": 0, "forma": "PIX",
                                        "periodicidade": None, "status": "pago", "created_at": datetime.now(UTC), "isento": True})
    rids = []
    yield cli, rids
    seed.db.servico_pedidos.delete_one({"pedido_id": pid})
    seed.db.motor_resultados.delete_many({"rid": {"$in": rids}})
    seed.db.lembretes_planejamento.delete_many({"rid": {"$in": rids}})


def test_consumidor_pdf_novo_modelo(cli_pago):
    tok, rids = cli_pago
    r = requests.post(f"{API}/motores/planejamento-empresario", json={"dados": PLAN}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text[:300]
    rid = r.json()["rid"]
    rids.append(rid)
    p = requests.get(f"{API}/motores/resultado/{rid}/pdf", headers=H(tok), timeout=T)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    txt = _pdf_text(p.content)
    print(txt[:800])
    for s in ("Aposentei!", "Relatório para o cliente", "RESUMO DO RESULTADO", "Passo a passo de aplicação", "Cliente:", "Emissão:", "Documento:", "Situação:"):
        assert s in txt, f"faltou '{s}' no PDF"
    assert f"#{rid[-8:].upper()}" in txt
    assert "TEST_ Iter203 Cliente" in txt


def test_consumidor_pdf_404_outro_rid(cli):
    r = requests.get(f"{API}/motores/resultado/rid_inexistente_203/pdf", headers=H(cli), timeout=T)
    assert r.status_code == 404
