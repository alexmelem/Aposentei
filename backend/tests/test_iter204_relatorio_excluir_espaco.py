"""Iter204: relatório (cliente/emissão no resultado, selo e plural no PDF, cabeçalho de seção repetido) e exclusão do espaço pelo proprietário
(POST /api/office/excluir: 400 confirmação errada, 403 não proprietário, 409 assinatura paga ativa, ok some de GET /api/espacos). Só espaços TEST_ criados aqui."""
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv('/app/frontend/.env')
import iter169_seed as seed  # noqa: E402

UTC = timezone.utc
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
T = 90
PLAN = {"cliente": "TEST_ Iter204 Cliente", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim", "socio_sem_inss": "nao"}


def H(tok, **extra):
    return {"Authorization": f"Bearer {tok}", **extra}


def _pages(b: bytes) -> list:
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(BytesIO(b)).pages]


# ---------------- relatório do consumidor: cliente, emissão, selo e plural
@pytest.fixture(scope="module")
def cli_pago():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"login cliente falhou {r.status_code}")
    tok = r.json()["session_token"]
    uid = seed.db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
    pid = f"sp_TEST204_{uuid.uuid4().hex[:6]}"
    seed.db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "planejamento-empresario", "nome": "TEST_ planejamento", "centavos": 0, "forma": "PIX",
                                        "periodicidade": None, "status": "pago", "created_at": datetime.now(UTC), "isento": True})
    rids = []
    yield tok, rids
    seed.db.servico_pedidos.delete_one({"pedido_id": pid})
    seed.db.motor_resultados.delete_many({"rid": {"$in": rids}})
    seed.db.lembretes_planejamento.delete_many({"rid": {"$in": rids}})
    seed.db.passos_feitos.delete_many({"ref": {"$in": [f"motor:{x}" for x in rids]}})


def test_resultado_cliente_emissao_e_pdf(cli_pago):
    tok, rids = cli_pago
    r = requests.post(f"{API}/motores/planejamento-empresario", json={"dados": PLAN}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    rids.append(j["rid"])
    assert j.get("cliente") == PLAN["cliente"], j.get("cliente")
    assert j.get("em") and datetime.fromisoformat(j["em"]).date() == datetime.now(UTC).date()
    pend = sum(1 for a in j.get("achados") or [] if a.get("nivel") != "ok")
    p = requests.get(f"{API}/motores/resultado/{j['rid']}/pdf", headers=H(tok), timeout=T)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    txt = "\n".join(_pages(p.content))
    assert PLAN["cliente"] in txt
    em_br = datetime.fromisoformat(j["em"]).astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y")
    assert em_br in txt, "Emissão do PDF difere da data do resultado"
    assert "(s)" not in txt
    if pend == 0:
        assert "ANÁLISE CONCLUÍDA" in txt
    elif pend == 1:
        assert "1 PONTO DE ATENÇÃO" in txt and "1 ponto pede atenção" in txt
    else:
        assert f"{pend} PONTOS DE ATENÇÃO" in txt and f"{pend} pontos pedem atenção" in txt
    print("pendencias", pend)


def _r(n_pend, linhas=3):
    ach = [{"nivel": "atencao", "texto": f"Achado {i}"} for i in range(n_pend)] + [{"nivel": "ok", "texto": "Tudo certo"}]
    return {"titulo": "TEST_ Relatório", "resumo": [{"rotulo": "Valor", "valor": "R$ 1"}], "achados": ach,
            "blocos": [{"titulo": "SECAO LONGA TESTE", "itens": [{"rotulo": f"Item {i}", "valor": "texto " * 30} for i in range(linhas)]}],
            "roteiro": [{"onde": "INSS", "texto": "Faça"}], "aviso": "aviso"}


@pytest.mark.parametrize("n,selo,sit", [(0, "ANÁLISE CONCLUÍDA", "Pronto para seguir"), (1, "1 PONTO DE ATENÇÃO", "1 ponto pede atenção"),
                                        (3, "3 PONTOS DE ATENÇÃO", "3 pontos pedem atenção")])
def test_pdf_plural_unit(n, selo, sit):
    import relatorio_pdf
    txt = "\n".join(_pages(relatorio_pdf.gerar(_r(n), logo_png=None, cliente="TEST_ X", doc_id="#AB", emissao="01/12/2026")))
    assert selo in txt and sit in txt and "(s)" not in txt


def test_pdf_cabecalho_repetido_unit():
    import relatorio_pdf
    pages = _pages(relatorio_pdf.gerar(_r(1, linhas=80), logo_png=None, cliente="TEST_ X", doc_id="#AB", emissao="01/12/2026"))
    com = [i for i, t in enumerate(pages) if "SECAO LONGA TESTE" in t]
    print("paginas", len(pages), "com cabeçalho", com)
    assert len(com) >= 2, "cabeçalho da seção não se repete na quebra de página"


# ---------------- exclusão do espaço (só espaço TEST_ criado aqui)
@pytest.fixture
def espaco():
    uid, tok = seed.criar_usuario("TEST_ Iter204 Dono")
    r = requests.post(f"{API}/espacos", json={"catalogo": "escritorio", "nome": f"TEST_ Iter204 Espaço {uuid.uuid4().hex[:4]}"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    extra = []
    yield uid, tok, oid, extra
    for u in extra:
        seed.apagar(u, [])
    seed.apagar(uid, [oid])


def _ids(tok):
    r = requests.get(f"{API}/espacos", headers=H(tok), timeout=T)
    assert r.status_code == 200
    return [e["office_id"] for e in r.json()["espacos"]]


def test_excluir_confirmacao_errada_400(espaco):
    _, tok, oid, _ = espaco
    r = requests.post(f"{API}/office/excluir", json={"confirmar": "apagar"}, headers=H(tok, **{"X-Office-Id": oid}), timeout=T)
    assert r.status_code == 400 and r.json()["detail"] == "confirmacao_invalida", r.text
    assert oid in _ids(tok)


def test_excluir_nao_proprietario_403(espaco):
    _, _, oid, extra = espaco
    uid2, tok2 = seed.criar_usuario("TEST_ Iter204 Apoio")
    extra.append(uid2)
    seed.db.office_members.insert_one({"office_id": oid, "user_id": uid2, "email": "", "role": "apoio", "status": "ativo", "created_at": datetime.now(UTC)})
    r = requests.post(f"{API}/office/excluir", json={"confirmar": "EXCLUIR"}, headers=H(tok2, **{"X-Office-Id": oid}), timeout=T)
    assert r.status_code == 403, r.text
    assert seed.db.offices.find_one({"office_id": oid}).get("status") != "excluido"


def test_excluir_assinatura_paga_409(espaco):
    _, tok, oid, _ = espaco
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "plano": "ilim_escritorio_inter", "isento": False,
                                                                    "pago_ate": datetime.now(UTC) + timedelta(days=20)}}, upsert=True)
    r = requests.post(f"{API}/office/excluir", json={"confirmar": "EXCLUIR"}, headers=H(tok, **{"X-Office-Id": oid}), timeout=T)
    assert r.status_code == 409 and r.json()["detail"] == "cancele_a_assinatura", r.text
    assert oid in _ids(tok)


def test_excluir_ok_some_da_lista(espaco):
    _, tok, oid, _ = espaco
    assert oid in _ids(tok)
    r = requests.post(f"{API}/office/excluir", json={"confirmar": " excluir "}, headers=H(tok, **{"X-Office-Id": oid}), timeout=T)
    assert r.status_code == 200 and r.json().get("ok") is True, r.text
    assert oid not in _ids(tok)
    o = seed.db.offices.find_one({"office_id": oid}, {"_id": 0})
    assert o["status"] == "excluido" and o.get("excluido_em")
    print("offices.active após excluir:", o.get("active"))
    r2 = requests.get(f"{API}/office/members", headers=H(tok), timeout=T)
    assert r2.status_code == 403, r2.status_code
