"""Iteration 115: página do serviço pós-pagamento, consumo de crédito no espaço, estorno (estados/prazos), motor de conferência via API, transferência por código."""
import os
import re
import sys
import uuid
import copy

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
OWNER = ("test_owner_desat@exemplo.com", "Teste123!")
C = {"users": [], "pedidos": [], "estornos": [], "transf": [], "consumos": [], "offices": []}
S = {}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


def signup(tag):
    email = f"test_it115_{tag}_{RUN}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST It115 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    C["users"].append(r.json()["user"]["user_id"])
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}, r.json()["user"]["user_id"]


@pytest.fixture(scope="module")
def admin():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def owner():
    return login(*OWNER)


@pytest.fixture(scope="module")
def client():
    return signup("cli")


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for p in C["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for e in C["estornos"]:
        DB.estornos.delete_one({"estorno_id": e})
    for t in C["transf"]:
        DB.transferencias.delete_one({"transf_id": t})
    for k in C["consumos"]:
        DB.consumos.delete_many({"key": k})  # chave única gerada por este teste
    for uid in C["users"]:
        for c in ("servico_pedidos", "estornos", "transferencias", "transferencia_tentativas", "notifications", "documents", "conferencias_motor"):
            DB[c].delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    for o in C["offices"]:
        DB.offices.delete_one({"office_id": o})


def novo_pedido(admin, slug="relatorio-caso"):
    r = requests.post(f"{BASE}/servicos/{slug}/pedido", json={"forma": "PIX"}, headers=admin, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    C["pedidos"].append(d["pedido_id"])
    return d


def pedir_estorno(h, body):
    r = requests.post(f"{BASE}/estornos", json=body, headers=h, timeout=30)
    if r.status_code == 200:
        C["estornos"].append(r.json()["estorno_id"])
    return r


# ---- Página do serviço depois do pagamento
class TestServicoPagina:
    def test_admin_pedido_pago_e_pagina_liberada(self, admin):
        d = novo_pedido(admin)
        assert d["status"] == "pago" and d["isento"] is True
        r = requests.get(f"{BASE}/servicos/relatorio-caso/pagina", headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["liberado"] is True and p["pedido"]["pedido_id"] == d["pedido_id"]
        kinds = {x["kind"]: x for x in p["exigencias"]}
        assert kinds["cnis"]["obrigatorio"] is True and kinds["ctps"]["obrigatorio"] is False
        assert all("enviado" in x for x in p["exigencias"])
        assert p["pronto"] == kinds["cnis"]["enviado"]

    def test_cliente_pagina_nao_liberada(self, client):
        r = requests.get(f"{BASE}/servicos/relatorio-caso/pagina", headers=client[0], timeout=30)
        assert r.status_code == 200 and r.json()["liberado"] is False and r.json()["pedido"] is None

    def test_pagina_slug_inexistente_404(self, admin):
        assert requests.get(f"{BASE}/servicos/nao-existe-xyz/pagina", headers=admin, timeout=30).status_code == 404

    def test_pedidos_lista(self, admin):
        r = requests.get(f"{BASE}/servicos/pedidos", headers=admin, timeout=30)
        assert r.status_code == 200
        mine = [x for x in r.json() if x["pedido_id"] in C["pedidos"]]
        assert mine and "pode_desistir" in mine[0] and mine[0]["pode_desistir"] is True


# ---- Estorno (consumo parcial → TE-12, recusa sem motivo, contestação, aprovação, comprovante)
class TestEstorno:
    def test_consumo_parcial_fluxo_completo(self, admin):
        ped = [p for p in requests.get(f"{BASE}/servicos/pedidos", headers=admin, timeout=30).json() if p["pedido_id"] in C["pedidos"] and p["status"] == "pago"][0]
        r = pedir_estorno(admin, {"pedido_id": ped["pedido_id"], "gatilho": "consumo_parcial", "coberto": 12, "lido": 4})
        assert r.status_code == 200, r.text
        e = r.json()
        assert e["estado"] == "em_analise" and e["memoria"], e
        assert e["valor_devolver"] <= e["valor_pago"]
        assert "acompanhamento" in e and e["acompanhamento"]
        S["parcial"] = e
        # TE-12: nova contratação bloqueada no mesmo serviço
        r2 = requests.post(f"{BASE}/servicos/relatorio-caso/pedido", json={"forma": "PIX"}, headers=admin, timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"]["codigo"] == "TE-12", r2.text
        # comprovante só depois de concluído
        assert requests.get(f"{BASE}/estornos/{e['estorno_id']}/comprovante", headers=admin, timeout=30).status_code == 404
        # duplicado
        assert pedir_estorno(admin, {"pedido_id": ped["pedido_id"], "gatilho": "arrependimento"}).status_code == 409

    def test_admin_lista_e_recusa_exige_motivo(self, admin):
        eid = S["parcial"]["estorno_id"]
        r = requests.get(f"{BASE}/admin/estornos", headers=admin, timeout=30)
        assert r.status_code == 200 and any(x["estorno_id"] == eid and "titular" in x for x in r.json())
        r = requests.post(f"{BASE}/admin/estornos/{eid}/decidir", json={"aprovar": False}, headers=admin, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "motivo_obrigatorio"
        r = requests.post(f"{BASE}/admin/estornos/{eid}/decidir", json={"aprovar": False, "motivo": "TEST_ motivo de recusa"}, headers=admin, timeout=30)
        assert r.status_code == 200 and r.json()["estado"] == "recusado"

    def test_contestar_e_aprovar_gera_comprovante(self, admin):
        eid = S["parcial"]["estorno_id"]
        r = requests.post(f"{BASE}/estornos/{eid}/contestar", json={"motivo": "TEST_ discordo da recusa"}, headers=admin, timeout=30)
        assert r.status_code == 200 and r.json()["estado"] == "em_analise", r.text
        r = requests.post(f"{BASE}/admin/estornos/{eid}/decidir", json={"aprovar": True}, headers=admin, timeout=30)
        assert r.status_code == 200 and r.json()["estado"] == "concluido", r.text
        pdf = requests.get(f"{BASE}/estornos/{eid}/comprovante", headers=admin, timeout=30)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        lst = requests.get(f"{BASE}/estornos", headers=admin, timeout=30).json()
        mine = next(x for x in lst if x["estorno_id"] == eid)
        assert mine["acompanhamento"] and len(mine["historico"]) >= 5

    def test_arrependimento_aprova_e_conclui(self, admin):
        ped = novo_pedido(admin)  # após concluído, nova contratação volta a ser possível
        r = pedir_estorno(admin, {"pedido_id": ped["pedido_id"], "gatilho": "arrependimento"})
        assert r.status_code == 200 and r.json()["estado"] == "concluido", r.text
        assert r.json()["valor_devolver"] == (0 if r.json()["valor_pago"] == 0 else ped["centavos"])  # conta isenta (admin) não pagou: devolve 0 (iter116)

    def test_documento_nao_verificavel_te02_e_recaptura_recusada(self, admin):
        ped = novo_pedido(admin)
        r = pedir_estorno(admin, {"pedido_id": ped["pedido_id"], "gatilho": "documento_nao_verificavel"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "TE-02", r.text
        r = pedir_estorno(admin, {"pedido_id": ped["pedido_id"], "gatilho": "documento_nao_verificavel", "recusou_recaptura": True})
        assert r.status_code == 200 and r.json()["estado"] == "concluido", r.text

    def test_falha_tecnica_admin(self, admin):
        ped = novo_pedido(admin)
        r = requests.post(f"{BASE}/admin/estornos/falha-tecnica", json={"pedido_id": ped["pedido_id"], "motivo": "TEST_ falha no leitor"}, headers=admin, timeout=30)
        assert r.status_code == 200 and r.json()["estado"] == "concluido" and r.json()["gatilho"] == "falha_tecnica", r.text
        C["estornos"].append(r.json()["estorno_id"])

    def test_gatilho_invalido_422(self, admin):
        assert pedir_estorno(admin, {"pedido_id": "x", "gatilho": "falha_tecnica"}).status_code == 422


# ---- Motor de Conferência via API
class TestMotor:
    def test_executar_sem_percentual_e_sem_informacao(self, admin):
        from test_motor_estorno_puro import entrada
        e = entrada()
        e["pagamentos"]["competencias"].append({"comp": "2020-04", "devido_centavos": 300000, "pagos": None, "ancora": {"pagina": 1, "trecho": "04/2020"}})
        r = requests.post(f"{BASE}/admin/motor/executar", json={"entrada": e, "base": "base-teste-1"}, headers=admin, timeout=60)
        assert r.status_code == 200, r.text
        s = r.json()
        txt = str(s).lower()
        assert "%" not in txt and "chance" not in txt and "probabil" not in txt
        assert "contagem" in s and s["resultados"]
        pg3 = next(r_ for r_ in s["resultados"] if r_["regra"]["id"] == "PG-03")
        sit = {x["id"]: x["descricao"] for x in pg3["itens"]}
        assert sit["2020-04"] == "sem_informacao" and sit["2020-03"] == "nao_pago", sit
        assert "rmi" not in str([r_.get("valores") for r_ in s["resultados"]]).lower()

    def test_executar_sem_ancora_422(self, admin):
        from test_motor_estorno_puro import entrada
        e = entrada()
        for v in e["cnis"]["vinculos"]:
            v["ancora"] = {"pagina": None, "trecho": ""}
        for c in e["cnis"]["competencias"]:
            c["ancora"] = {}
        r = requests.post(f"{BASE}/admin/motor/executar", json={"entrada": e}, headers=admin, timeout=60)
        assert r.status_code == 422, f"{r.status_code} {r.text[:300]}"

    def test_motor_cliente_so_contagem(self, client):
        r = requests.get(f"{BASE}/conferencia/motor", headers=client[0], timeout=30)
        assert r.status_code == 200 and isinstance(r.json(), list)
        for m in r.json():
            assert "saida" not in m and "resultados" not in m and "contagem" in m

    def test_motor_executar_exige_admin(self, client):
        assert requests.post(f"{BASE}/admin/motor/executar", json={"entrada": {}}, headers=client[0], timeout=30).status_code in (401, 403)


# ---- Espaço: consumo de crédito do serviço
class TestEspacoServico:
    def test_pagina_e_usar_idempotente(self, owner):
        r = requests.get(f"{BASE}/espaco/servico/leitura-cnis/pagina", headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["creditos"] == 1 and p["exigencias"][0]["kind"] == "cnis" and "saldo" in p
        if not p["trava"]["pode"]:
            pytest.skip(f"serviço travado para o dono: {p['trava']}")
        if p["saldo"] < 1:  # iter116: este teste consome 1 crédito real do dono e a limpeza apaga o consumo; não rodar sem saldo
            pytest.skip("dono sem saldo de crédito")
        key = f"TEST_it115_{RUN}"
        C["consumos"] += [key, f"svc:{key}"]
        a = requests.post(f"{BASE}/espaco/servico/leitura-cnis/usar", json={"key": key}, headers=owner, timeout=30)
        assert a.status_code == 200, a.text
        b = requests.post(f"{BASE}/espaco/servico/leitura-cnis/usar", json={"key": key}, headers=owner, timeout=30)
        assert b.status_code == 200 and b.json()["consumo"].get("repetido") is True, b.text
        assert a.json()["exigencias"][0]["kind"] == "cnis"
        p2 = requests.get(f"{BASE}/espaco/servico/leitura-cnis/pagina", headers=owner, timeout=30).json()
        assert p2["saldo"] == p["saldo"] - 1, (p["saldo"], p2["saldo"])

    def test_saldo_insuficiente_402(self, owner):
        saldo = requests.get(f"{BASE}/espaco/servico/analise-revisao/pagina", headers=owner, timeout=30).json()
        if saldo["saldo"] >= 5 or not saldo["trava"]["pode"]:
            pytest.skip(f"saldo {saldo['saldo']} suficiente/trava; 402 não testável sem drenar créditos reais")
        r = requests.post(f"{BASE}/espaco/servico/analise-revisao/usar", json={"key": f"TEST_it115b_{RUN}"}, headers=owner, timeout=30)
        assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente"


# ---- Levar ao advogado: transferência por código
class TestTransferencia:
    def test_consentimento_obrigatorio(self, client):
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio"], "consentimento": False}, headers=client[0], timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "consentimento_obrigatorio"
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["xpto"], "consentimento": True}, headers=client[0], timeout=30)
        assert r.status_code == 400

    def test_fluxo_completo(self, client, owner):
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio", "mapa_prova"], "consentimento": True}, headers=client[0], timeout=30)
        assert r.status_code == 200, r.text
        t = r.json()
        C["transf"].append(t["transf_id"])
        assert re.fullmatch(r"\d{6}", t["codigo"]) and t["status"] == "aguardando" and "codigo_hash" not in t
        lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=client[0], timeout=30).json()
        assert any(x["transf_id"] == t["transf_id"] and "codigo" not in x for x in lst)
        g = requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": t["codigo"]}, headers=owner, timeout=30)
        assert g.status_code == 200 and g.json()["status"] == "vinculada", g.text
        assert requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": t["codigo"]}, headers=owner, timeout=30).status_code == 404
        o = requests.get(f"{BASE}/office/transferencias/{t['transf_id']}", headers=owner, timeout=30)
        assert o.status_code == 200, o.text
        ob = o.json()
        assert "relatorio" in ob and "mapa_prova" in ob and "documentos" not in ob
        d = requests.get(f"{BASE}/office/transferencias/{t['transf_id']}/documentos/doc_x", headers=owner, timeout=30)
        assert d.status_code == 403 and d.json()["detail"] == "fora_do_escopo"
        dv = requests.post(f"{BASE}/office/transferencias/{t['transf_id']}/devolutiva", json={"titulo": "TEST_ Parecer", "texto": "TEST_ texto da devolutiva"}, headers=owner, timeout=30)
        assert dv.status_code == 200
        lst = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=client[0], timeout=30).json()
        mine = next(x for x in lst if x["transf_id"] == t["transf_id"])
        assert mine["status"] == "vinculada" and mine["escritorio"] and mine["devolutivas"][0]["titulo"] == "TEST_ Parecer"
        rv = requests.delete(f"{BASE}/app/casos/meu/transferencia/{t['transf_id']}", headers=client[0], timeout=30)
        assert rv.status_code == 200
        o = requests.get(f"{BASE}/office/transferencias/{t['transf_id']}", headers=owner, timeout=30)
        assert o.status_code == 403 and o.json()["detail"] == "acesso_revogado"
        assert requests.post(f"{BASE}/office/transferencias/{t['transf_id']}/devolutiva", json={"titulo": "TEST_ x", "texto": "TEST_ depois"}, headers=owner, timeout=30).status_code == 403

    def test_cinco_erros_bloqueiam_429(self):
        h, uid = signup("adv")
        r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": f"TEST_Adv {RUN}", "cnpj": "11222333000181"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        oid = r.json().get("office_id") or (r.json().get("espaco") or {}).get("office_id")
        if oid:
            C["offices"].append(oid)
        codes = [requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": f"00000{i}"}, headers=h, timeout=30).status_code for i in range(6)]
        assert codes[:5] == [404] * 5 and codes[5] == 429, codes


# ---- Planos anual (AR)
def test_plano_pro_anual():
    import cobranca as cob
    x = cob.exibicao_plano("pro", "anual")
    assert x["casos_completos"] == 11 and x["credito_adicional_texto"] == "mais crédito equivalente a 50 por cento de um caso"
