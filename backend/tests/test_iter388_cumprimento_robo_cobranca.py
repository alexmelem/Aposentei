# Iter388: cumprimento de sentença (CRUD/cálculo/PDF/leitura IA), robô do WhatsApp (GET/PUT/reset) e cobrança preenchida (conta em aberto)
# Requires: python ui_setup_iter387_modelos.py setup (/tmp/iter387.json) and ui_setup_iter375.py setup (/tmp/iter375.json)
import io
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE_URL + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if not os.path.exists("/tmp/iter387.json"):
    pytest.skip("run ui_setup_iter387_modelos.py setup first", allow_module_level=True)
ST = json.load(open("/tmp/iter387.json"))
OID = ST["office_id"]
H = {"Authorization": f"Bearer {ST['token']}", "X-Office-Id": OID}


def _h375(k):
    d = json.load(open("/tmp/iter375.json"))[k]
    return {"Authorization": f"Bearer {d['token']}", "X-Office-Id": d["office_id"]}


@pytest.fixture(scope="module")
def cump():
    r = requests.post(f"{API}/office/cumprimentos", headers=H, json={"titulo": "TEST_cump"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    yield d["cump_id"]
    requests.delete(f"{API}/office/cumprimentos/{d['cump_id']}", headers=H, timeout=30)
    db.cumprimentos.delete_many({"office_id": OID})


# ---- cumprimento: CRUD + perfil
class TestCumprimentoCrud:
    def test_create_list_detail(self, cump):
        lst = requests.get(f"{API}/office/cumprimentos", headers=H, timeout=30).json()
        assert any(x["cump_id"] == cump and x["titulo"] == "TEST_cump" for x in lst)
        d = requests.get(f"{API}/office/cumprimentos/{cump}", headers=H, timeout=30).json()
        assert d["cump_id"] == cump and d["resultado"] is None and d["documentos"] == []

    @pytest.mark.parametrize("k", ["contabil", "empresa"])
    def test_other_kinds_403(self, k):
        r = requests.post(f"{API}/office/cumprimentos", headers=_h375(k), json={"titulo": "TEST_x"}, timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "CS-01"

    def test_pdf_409_before_calc(self, cump):
        r = requests.get(f"{API}/office/cumprimentos/{cump}/pdf", headers=H, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CS-09"

    def test_delete_then_404(self):
        cid = requests.post(f"{API}/office/cumprimentos", headers=H, json={"titulo": "TEST_del"}, timeout=30).json()["cump_id"]
        assert requests.delete(f"{API}/office/cumprimentos/{cid}", headers=H, timeout=30).json() == {"ok": True}
        assert requests.get(f"{API}/office/cumprimentos/{cid}", headers=H, timeout=30).status_code == 404


# ---- cumprimento: motor de cálculo
class TestCumprimentoCalculo:
    def _calc(self, cid, body):
        return requests.post(f"{API}/office/cumprimentos/{cid}/calcular", headers=H, json=body, timeout=90)

    def test_previdenciario_renda(self, cump):
        r = self._calc(cump, {"tipo": "previdenciario", "modo": "renda", "rmi": 1412, "dib": "2020-03-10", "fim": "2023-08-20", "reajuste": "inss",
                              "decimo": True, "citacao": "2020-09-01", "sentenca": "2022-05-10", "honorarios_pct": 10, "multa_523": True, "honorarios_523": True})
        assert r.status_code == 200, r.text
        d = r.json(); t = d["totais"]
        print(json.dumps({k: d[k] for k in ("totais", "honorarios", "debito", "multa_523", "total_geral", "faltam_indices", "completo")}, ensure_ascii=False))
        assert t["corrigido"] >= t["diferenca"] > 0
        assert t["selic"] > 0 and t["juros"] > 0
        assert d["multa_523"] == 0 and d["honorarios_523"] == 0
        assert 0 < t["ate_sentenca"] < t["total"]
        assert abs(d["honorarios"] - round(t["ate_sentenca"] * 0.10, 2)) < 0.02
        assert any(l["competencia"].startswith("13/") for l in d["linhas"])
        # parcelas after 12/2021: no juros (only Selic)
        late = [l for l in d["linhas"] if l["competencia"] == "06/2023"][0]
        assert late["juros"] == 0 and late["selic"] > 0 and late["fator"] == 1.0
        assert abs(d["total_geral"] - round(t["total"] + d["honorarios"], 2)) < 0.02

    def test_pdf_after_calc(self, cump):
        r = requests.get(f"{API}/office/cumprimentos/{cump}/pdf", headers=H, timeout=60)
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"

    def test_civel_valor_523(self, cump):
        r = self._calc(cump, {"tipo": "civel", "modo": "valor", "valor": 10000, "data_base": "2022-01-15", "citacao": "2022-02-01",
                              "honorarios_pct": 10, "honorarios_base": "total", "multa_523": True, "honorarios_523": True})
        assert r.status_code == 200, r.text
        d = r.json(); t = d["totais"]
        print("civel", t, d["debito"], d["multa_523"], d["total_geral"])
        assert t["corrigido"] > 10000 and t["juros"] > 0 and t["selic"] == 0
        assert d["multa_523"] == round(d["debito"] * 0.1, 2) == d["honorarios_523"]
        assert abs(d["total_geral"] - (d["debito"] + d["multa_523"] + d["honorarios_523"])) < 0.02

    def test_fazenda_no_523(self, cump):
        r = self._calc(cump, {"tipo": "fazenda", "modo": "valor", "valor": 5000, "data_base": "2019-06-01", "citacao": "2019-08-01", "multa_523": True})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["multa_523"] == 0 and d["honorarios_523"] == 0 and d["totais"]["selic"] > 0
        assert "IPCAE" in d["linhas"][0]["indice"]

    def test_planilha(self, cump):
        r = self._calc(cump, {"tipo": "previdenciario", "modo": "planilha", "citacao": "2021-01-01", "sentenca": "2021-06-30",
                              "parcelas": [{"competencia": "01/2021", "devido": 1500, "pago": 500}, {"competencia": "13/2021", "devido": 1500},
                                           {"competencia": "xx", "devido": 9}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert len(d["linhas"]) == 2 and d["linhas"][0]["diferenca"] == 1000
        # Súmula 111: só 01/2021 entra na base
        assert abs(d["honorarios_base_valor"] - d["linhas"][0]["total"]) < 0.02

    @pytest.mark.parametrize("body,code", [
        ({"modo": "planilha", "parcelas": []}, "CS-04"),
        ({"tipo": "civel", "modo": "valor", "valor": 100}, "CS-05"),
        ({"modo": "renda", "rmi": 1000, "dib": "2022-01-01", "fim": "2021-01-01"}, "CS-06"),
        ({"modo": "renda", "rmi": 1000, "dib": "1970-01-01", "fim": "2020-01-01"}, "CS-07"),
        ({"modo": "renda", "rmi": 1000, "dib": "2020-01-01", "fim": "2021-01-01", "data_calculo": "2030-01-01"}, "CS-08"),
    ])
    def test_validation(self, cump, body, code):
        r = self._calc(cump, body)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == code, r.text

    def test_invalid_date_pydantic_422(self, cump):
        assert self._calc(cump, {"modo": "renda", "rmi": 1000, "dib": "31/02/2020", "fim": "2021-01-01"}).status_code == 422


def _pdf_sentenca() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b, pagesize=A4); y = 800
    for ln in ["PODER JUDICIARIO - JUSTICA FEDERAL - 1a Vara Federal de Campinas", "Processo 5001234-56.2021.4.03.6105",
               "Autor: TEST Jose da Silva   Reu: Instituto Nacional do Seguro Social - INSS", "SENTENCA",
               "Julgo PROCEDENTE o pedido para condenar o INSS a conceder aposentadoria por idade ao autor,",
               "com DIB em 10/03/2020 e RMI de R$ 1.412,00, pagando as parcelas vencidas desde a DIB, corrigidas pelo",
               "INPC e com juros de mora desde a citacao (ocorrida em 01/09/2020), observada a EC 113/2021.",
               "Condeno o reu em honorarios de 10% sobre as parcelas vencidas ate esta sentenca (Sumula 111 do STJ).",
               "Campinas, 10 de maio de 2022. Juiz Federal TEST."]:
        c.drawString(40, y, ln); y -= 20
    c.save(); return b.getvalue()


# ---- cumprimento: leitura IA (1 crédito)
class TestCumprimentoLeitura:
    def test_402_without_credits(self, cump):
        db.credit_grants.delete_many({"office_id": OID, "origem": "TEST"})
        r = requests.post(f"{API}/office/cumprimentos/{cump}/documentos", headers=H, files={"file": ("sentenca.pdf", _pdf_sentenca(), "application/pdf")}, timeout=60)
        assert r.status_code == 402 and r.json()["detail"] == "saldo_insuficiente", r.text

    def test_read_sentenca_1_credit(self, cump):
        now = datetime.now(timezone.utc)
        db.credit_grants.insert_one({"grant_id": f"gr_TEST_{uuid.uuid4().hex[:6]}", "office_id": OID, "tipo": "pacote", "prioridade": 2, "concedido": 20, "bonus": 0,
                                     "quantidade": 20, "valor_pago": 0, "origem": "TEST", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
        r = requests.post(f"{API}/office/cumprimentos/{cump}/documentos", headers=H, files={"file": ("sentenca.pdf", _pdf_sentenca(), "application/pdf")}, timeout=180)
        assert r.status_code == 200, r.text
        d = r.json()
        print(json.dumps({"dados": d["dados"], "nec": d["documentos_necessarios"][:4], "consumo": d["consumo"]}, ensure_ascii=False)[:1500])
        assert d["consumo"].get("creditos") == 1, d["consumo"]
        assert isinstance(d["documentos_necessarios"], list) and len(d["documentos"]) == 1
        assert d["dados"], "no dados extracted"


# ---- robô do WhatsApp: config
class TestRobo:
    def test_get_default(self):
        d = requests.get(f"{API}/office/whatsapp/bot", headers=H, timeout=30).json()
        assert d["pode"] is True and len(d["opcoes"]) == 5 and d["opcoes"][0]["acao"] == "menu" and d["etapas"]

    def test_put_wb01(self):
        r = requests.put(f"{API}/office/whatsapp/bot", headers=H, timeout=30, json={"ativo": False, "saudacao": "Olá {nome}!", "msg_atendente": "Já aviso a equipe",
                                                                                        "msg_invalida": "Não entendi", "opcoes": [{"titulo": "Menu vazio", "acao": "menu", "filhos": []}]})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "WB-01"

    def test_put_persist_and_blank_invalid(self):
        etapa = requests.get(f"{API}/office/whatsapp/bot", headers=H, timeout=30).json()["etapas"][0]["key"]
        body = {"ativo": True, "saudacao": "Olá {nome}! TEST", "msg_atendente": "Já aviso a equipe", "msg_invalida": "Não entendi",
                "opcoes": [{"titulo": "TEST Op1", "acao": "atendente", "area": "AREA_INEXISTENTE", "etapa": etapa},
                           {"titulo": "TEST Op2", "acao": "responder", "resposta": "Resposta", "etapa": "etapa_falsa", "filhos": [{"titulo": "dropme"}]},
                           {"titulo": "TEST Op3", "acao": "menu", "filhos": [{"titulo": "Sub", "acao": "atendente"}]}]}
        r = requests.put(f"{API}/office/whatsapp/bot", headers=H, json=body, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/office/whatsapp/bot", headers=H, timeout=30).json()
        assert g["ativo"] is True and [o["titulo"] for o in g["opcoes"]] == ["TEST Op1", "TEST Op2", "TEST Op3"]
        assert g["opcoes"][0]["area"] == "" and g["opcoes"][0]["etapa"] == etapa
        assert g["opcoes"][1]["etapa"] == "" and g["opcoes"][1]["filhos"] == []
        assert g["opcoes"][2]["filhos"][0]["titulo"] == "Sub"

    def test_put_option_limit(self):
        ops = [{"titulo": f"Op{i}", "acao": "atendente"} for i in range(10)]
        r = requests.put(f"{API}/office/whatsapp/bot", headers=H, timeout=30, json={"saudacao": "Olá {nome}!", "msg_atendente": "Já aviso", "msg_invalida": "Não entendi", "opcoes": ops})
        assert r.status_code == 422

    def test_reset_conversa(self):
        db.office_wa_conversas.update_one({"office_id": OID, "phone": ST["phone"]}, {"$set": {"fila": True, "bot": {"humano_em": datetime.now(timezone.utc)}}})
        r = requests.post(f"{API}/office/whatsapp/conversas/{ST['phone']}/robo", headers=H, timeout=30)
        assert r.status_code == 200
        cv = db.office_wa_conversas.find_one({"office_id": OID, "phone": ST["phone"]})
        assert cv["fila"] is False and cv["bot"] == {}
        assert requests.post(f"{API}/office/whatsapp/conversas/5511000000000/robo", headers=H, timeout=30).status_code == 404


# ---- cobrança preenchida: conta em aberto
class TestContaAberta:
    @pytest.fixture(scope="class")
    def cli(self):
        cid = db.office_clients.find_one({"office_id": OID})["client_id"]
        hoje = datetime.now(timezone.utc).date()
        ids = []
        for valor, venc, pago, rem in [(900.0, hoje + timedelta(days=20), None, None), (1234.5, hoje - timedelta(days=10), None, None),
                                       (50.0, hoje - timedelta(days=40), hoje.isoformat(), None), (70.0, hoje - timedelta(days=60), None, datetime.now(timezone.utc)),
                                       (60.0, hoje - timedelta(days=90), None, None)]:
            lid = f"lc_TEST_{uuid.uuid4().hex[:8]}"; ids.append(lid)
            db.gestao_lanc.insert_one({"lanc_id": lid, "office_id": OID, "client_id": cid, "tipo": "receber" if valor != 60.0 else "pagar", "valor": valor,
                                       "vencimento": venc.isoformat(), "pago_em": pago, "removido_em": rem, "descricao": "TEST_honorarios"})
        yield cid, hoje
        db.gestao_lanc.delete_many({"lanc_id": {"$in": ids}})

    def test_oldest_overdue(self, cli):
        cid, hoje = cli
        c = requests.get(f"{API}/office/crm/respostas", headers=H, params={"client_id": cid}, timeout=30).json()["conta"]
        v = (hoje - timedelta(days=10))
        assert c["valor"] == "R$ 1.234,50" and c["data"] == v.strftime("%d/%m/%Y") and c["atrasada"] is True, c

    def test_none_cases(self, cli):
        assert requests.get(f"{API}/office/crm/respostas", headers=H, timeout=30).json()["conta"] is None
        assert requests.get(f"{API}/office/crm/respostas", headers=H, params={"client_id": "oc_naoexiste"}, timeout=30).json()["conta"] is None
        # client of another office not visible
        assert requests.get(f"{API}/office/crm/respostas", headers=_h375("contabil"), params={"client_id": cli[0]}, timeout=30).json().get("conta") is None

    def test_disparo_without_whatsapp_409(self, cli):
        r = requests.post(f"{API}/office/crm/disparos", headers=H, json={"texto": "Olá {nome}, sua parcela de {valor} vence em {data}.", "etapas": ["triagem"]}, timeout=30)
        assert r.status_code in (409, 422), r.text
        print("disparo", r.status_code, r.text[:200])
