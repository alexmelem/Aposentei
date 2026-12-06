"""Iter150: oferta 10% correlatos (/ofertas, /servicos/{slug}/pagina, _ofertas), PPP no escritório (escritorio + contabil, crédito idempotente),
carta de correção do PPP (consumidor), média corrigida INPC + vínculos no /simulacao/consumidor/documentos e edição de vínculos (/tempo).
Cria só dados TEST_ e apaga por id. NUNCA chama POST /servicos/{slug}/pedido. IA real. Rode com -n 0."""
import io
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401,E402
from test_iter146_cobranca_simulador_vinculos_pericia import BASE, DB  # noqa: E402
from test_iter149_ppp_conferencia import ppp_pdf  # noqa: E402
import server  # noqa: E402

SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "pedidos": [], "docs": [], "ppp": []}
E = {}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it150_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It150 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


def plantar(uid, slug):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX", "status": "pago",
                                   "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    C["pedidos"].append(pid)


def pdf(linhas):
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=A4)
    y = 810
    for ln in linhas:
        c.setFont("Helvetica", 8)
        c.drawString(20, y, ln)
        y -= 12
    c.save()
    return b.getvalue()


CNIS = ["CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS  Extrato Previdenciario", "NIT: 123.45678.90-1  CPF: 529.982.247-25  Nome: TEST MARIA DA SILVA",
        "Data de nascimento: 10/05/1968  Sexo: Feminino",
        "Seq 1  NIT 123.45678.90-1  Codigo Emp 11.111.111/0001-11  Origem do Vinculo: TEST PADARIA PAO BOM LTDA  Tipo: Empregado",
        "Data Inicio: 01/02/2018  Data Fim: 31/12/2020  Ult. Remun.: 12/2020",
        "Remuneracoes: 01/2019 2.000,00  02/2019 2.000,00  03/2019 2.000,00  04/2019 2.000,00  05/2019 2.000,00  06/2019 2.000,00",
        "07/2019 2.000,00  08/2019 2.000,00  09/2019 2.000,00  10/2019 2.000,00  11/2019 2.000,00  12/2019 2.000,00",
        "01/2020 2.100,00  02/2020 2.100,00  03/2020 2.100,00  04/2020 2.100,00  05/2020 2.100,00  06/2020 2.100,00",
        "Seq 2  Codigo Emp 22.222.222/0001-22  Origem do Vinculo: TEST METALURGICA ALFA LTDA  Tipo: Empregado",
        "Data Inicio: 01/03/2021  Data Fim: 30/06/2023  Ult. Remun.: 06/2023",
        "Remuneracoes: 01/2022 3.000,00  02/2022 3.000,00  03/2022 3.000,00  04/2022 3.000,00  05/2022 3.000,00  06/2022 3.000,00",
        "07/2022 3.000,00  08/2022 3.000,00  09/2022 3.000,00  10/2022 3.000,00  11/2022 3.000,00  12/2022 3.000,00"]


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["uid"], E["h"] = conta("cons")
    E["uid2"], E["h2"] = conta("velho")
    for k in ("escritorio", "contabil"):
        _, h = conta(f"dono_{k}")
        r = requests.post(f"{BASE}/offices", json={"name": f"TEST It150 {k} {SUF}", "kind": k}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        C["offices"].append(r.json()["office_id"])
        E[k] = (h, r.json()["office_id"])
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": C["docs"]}})
    DB.ppp_analyses.delete_many({"analysis_id": {"$in": C["ppp"]}})
    for oid in C["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("simulacoes", "pericias", "servico_pedidos", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- Oferta especial 10%
def test_ofertas_sem_conclusao_vazio():
    r = requests.get(f"{BASE}/ofertas", headers=E["h"], timeout=30)
    assert r.status_code == 200 and r.json()["pct"] == 10 and r.json()["itens"] == [], r.text


def test_ofertas_depois_simulacao_concluida():
    DB.simulacoes.insert_one({"user_id": E["uid"], "resultado": {"x": 1}, "em": datetime.now(timezone.utc)})
    plantar(E["uid"], "simulacao-beneficio")
    r = requests.get(f"{BASE}/ofertas", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    it = {i["slug"]: i for i in r.json()["itens"]}
    print("OFERTAS", it)
    assert set(it) <= set(server.CORRELATOS["simulacao-beneficio"]) and it, it
    for i in it.values():
        assert i["origem"] == "simulacao-beneficio"
        assert i["preco_oferta_centavos"] == round(i["preco_centavos"] * 0.9), i
    E["of_slug"] = next(iter(it))
    E["of"] = it[E["of_slug"]]


def test_pagina_correlato_traz_oferta_e_origem_nao():
    r = requests.get(f"{BASE}/servicos/{E['of_slug']}/pagina", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    o = r.json()["oferta"]
    assert o and o["pct"] == 10 and o["preco_oferta_centavos"] == E["of"]["preco_oferta_centavos"], r.json()
    r = requests.get(f"{BASE}/servicos/simulacao-beneficio/pagina", headers=E["h"], timeout=30)
    assert r.status_code == 200 and r.json()["oferta"] is None and r.json()["liberado"] is True


def test_oferta_some_quando_correlato_pago_e_funcao_direta():
    # não usar asyncio.run(server._ofertas(...)) aqui: prende o cliente motor a um loop e quebra o fixture do test_iter149 (_ppp_conferir -> None)
    assert E["of_slug"] in {i["slug"] for i in requests.get(f"{BASE}/ofertas", headers=E["h"], timeout=30).json()["itens"]}
    plantar(E["uid"], E["of_slug"])
    r = requests.get(f"{BASE}/ofertas", headers=E["h"], timeout=30)
    assert E["of_slug"] not in {i["slug"] for i in r.json()["itens"]}


def test_oferta_expira_15_dias_pericia():
    DB.pericias.insert_one({"user_id": E["uid2"], "em": datetime.now(timezone.utc) - timedelta(days=20)})
    r = requests.get(f"{BASE}/ofertas", headers=E["h2"], timeout=30)
    assert r.json()["itens"] == [], r.text
    DB.pericias.update_one({"user_id": E["uid2"]}, {"$set": {"em": datetime.now(timezone.utc)}})
    r = requests.get(f"{BASE}/ofertas", headers=E["h2"], timeout=30)
    assert {i["slug"] for i in r.json()["itens"]} == {"recurso-negativa"}, r.text


# ---- PPP no escritório (advogado e contador)
@pytest.mark.parametrize("kind,slug", [("escritorio", "leitura-cnis-ppp"), ("contabil", "mapa-tecnico-tempo-especial")])
def test_office_ppp_conferir_cobra_uma_vez(kind, slug):
    h, oid = E[kind]
    E.setdefault("ppp_bytes", ppp_pdf())  # reportlab grava data/ID no PDF: gerar uma vez só para testar o mesmo arquivo
    files = {"file": ("ppp_test.pdf", E["ppp_bytes"], "application/pdf")}
    r = requests.post(f"{BASE}/office/ppp/conferir", files=files, data={"trabalhador": "TEST Joao"}, headers=h, timeout=180)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["periodos"] and isinstance(j["gerais"], list) and j["precedentes"] and j["carta"], j.keys()
    ids = {p["id"] for p in j["precedentes"]}
    assert "TNU-88" not in ids
    assert any("TEST Joao" in p for p in j["carta"])
    c = j["consumo"]
    print(kind, "CONSUMO", c, "PRECEDENTES", ids)
    assert c["status"] == "debitado" and c.get("creditos", 0) >= 1, c
    assert c["servico"] == slug and DB.consumos.find_one({"office_id": oid, "servico": slug}), c
    r = requests.post(f"{BASE}/office/ppp/conferir", files={"file": ("ppp_test.pdf", E["ppp_bytes"], "application/pdf")}, headers=h, timeout=180)
    assert r.status_code == 200 and r.json()["consumo"].get("repetido") is True, r.json().get("consumo")
    E.setdefault("conf", {"periodos": j["periodos"], "gerais": j["gerais"], "precedentes": j["precedentes"], "dados": {"empresa": j.get("empresa")}})


def test_office_ppp_arquivo_invalido_400():
    h, _ = E["escritorio"]
    r = requests.post(f"{BASE}/office/ppp/conferir", files={"file": ("x.txt", b"hello", "text/plain")}, headers=h, timeout=30)
    assert r.status_code == 400 and r.json()["detail"]["codigo"] == "PP-01", r.text


def test_office_ppp_consumidor_sem_escritorio_negado():
    r = requests.post(f"{BASE}/office/ppp/conferir", files={"file": ("p.pdf", ppp_pdf(), "application/pdf")}, headers=E["h2"], timeout=30)
    assert r.status_code in (401, 403, 404), r.text


# ---- Carta à empresa
def test_carta_404_sem_analise():
    r = requests.get(f"{BASE}/ppp/carta-correcao", headers=E["h2"], timeout=30)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PP-03" and r.json()["detail"]["texto"], r.text


def test_carta_pdf_com_analise_liberada():
    aid = f"ppp_test{uuid.uuid4().hex[:8]}"
    DB.ppp_analyses.insert_one({"analysis_id": aid, "user_id": E["uid2"], "status": "liberado", "conferencia": E["conf"], "created_at": datetime.now(timezone.utc)})
    C["ppp"].append(aid)
    r = requests.get(f"{BASE}/ppp/carta-correcao", headers=E["h2"], timeout=60)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF", r.text[:300]


# ---- Simulador: leitura CNIS -> média INPC + vínculos; edição
def test_documentos_media_corrigida_e_vinculos():
    plantar(E["uid2"], "simulacao-beneficio")
    r = requests.post(f"{BASE}/upload", files={"file": ("cnis_test.pdf", pdf(CNIS), "application/pdf")}, data={"kind": "cnis"}, headers=E["h2"], timeout=60)
    assert r.status_code == 200, r.text
    C["docs"].append(r.json()["doc_id"])
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=E["h2"], timeout=240)
    assert r.status_code == 200, r.text
    j = r.json()
    t = j["tempo"]
    print("TEMPO", {k: t.get(k) for k in ("media_centavos", "media_nominal_centavos", "corrigido_ate")}, "VINC", j["vinculos"], "REM", len(j["remuneracoes"]))
    assert len(j["vinculos"]) == 2 and all(v["fonte"] == "cnis" for v in j["vinculos"]), j["vinculos"]
    assert len(j["remuneracoes"]) >= 20
    assert t["corrigido_ate"] and t["media_nominal_centavos"] and t["media_centavos"] > t["media_nominal_centavos"], t
    E["vinc"] = j["vinculos"]
    u = requests.get(f"{BASE}/simulacao/consumidor/ultima", headers=E["h2"], timeout=30)
    assert u.status_code == 200, u.text
    print("ULTIMA keys", list((u.json() or {}).keys()))


def test_tempo_editar_vinculos():
    vs = [{k: v.get(k) for k in ("empregador", "inicio", "fim", "ultima", "fonte")} for v in E["vinc"]]
    r = requests.post(f"{BASE}/simulacao/consumidor/tempo", json={"vinculos": vs}, headers=E["h2"], timeout=30)
    assert r.status_code == 200, r.text
    base = r.json()["tc"]
    vs2 = vs + [{"empregador": "TEST Loja Beta", "inicio": "2024-01-01", "fim": "2024-12-31", "ultima": None, "fonte": "manual"}]
    r2 = requests.post(f"{BASE}/simulacao/consumidor/tempo", json={"vinculos": vs2}, headers=E["h2"], timeout=30)
    print("TC", base, r2.json())
    assert r2.status_code == 200 and r2.json()["tc"] != base, r2.text
    r3 = requests.post(f"{BASE}/simulacao/consumidor/tempo", json={"vinculos": [{"empregador": "TEST X", "inicio": "2020-05-01", "fim": "2020-01-01", "fonte": "manual"}]}, headers=E["h2"], timeout=30)
    assert r3.status_code == 422 and r3.json()["detail"]["codigo"] == "SD-03", r3.text
    s = DB.simulacoes.find_one({"user_id": E["uid2"]}, {"_id": 0, "leitura.vinculos": 1})
    assert len(s["leitura"]["vinculos"]) == 3


def test_tempo_sem_pagamento_402():
    r = requests.post(f"{BASE}/simulacao/consumidor/tempo", json={"vinculos": []}, headers=E["escritorio"][0], timeout=30)
    assert r.status_code == 402, r.text
