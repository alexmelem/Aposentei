# Iter390: admin platform fee (GET/PUT /admin/baas), charge from Financeiro (POST /office/gestao/lancamentos/{lid}/cobrar guards,
# webhook auto-baixa over HTTP with seeded transaction) and petição de cumprimento de sentença (DOCX).
# Requires: python ui_setup_iter387_modelos.py setup (/tmp/iter387.json) and /tmp/iter375.json (contabil office). Never calls Asaas.
import io
import json
import os
import secrets
import sys
import uuid
from datetime import datetime, timedelta, timezone

import docx
import pytest
import requests
from dotenv import load_dotenv, dotenv_values
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
_env = dotenv_values("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(_env["MONGO_URL"])[_env["DB_NAME"]]
WH_TOK = _env.get("ASAAS_WEBHOOK_TOKEN") or ""
ST = json.load(open("/tmp/iter387.json"))
OID = ST["office_id"]
H = {"Authorization": f"Bearer {ST['token']}", "X-Office-Id": OID}
TOMORROW = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# ---- Admin: platform fee
class TestAdminTaxa:
    def test_get_and_put_and_restore(self, admin_h):
        r = requests.get(f"{API}/admin/baas", headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["taxa_pct"], (int, float)) and isinstance(d["contas"], int) and isinstance(d["aprovadas"], int)
        prev = d["taxa_pct"]
        try:
            r = requests.put(f"{API}/admin/baas", headers=admin_h, json={"taxa_pct": 3.456}, timeout=30)
            assert r.status_code == 200 and r.json()["taxa_pct"] == 3.46, r.text
            assert requests.get(f"{API}/admin/baas", headers=admin_h, timeout=30).json()["taxa_pct"] == 3.46
            for v in (0, 20):
                assert requests.put(f"{API}/admin/baas", headers=admin_h, json={"taxa_pct": v}, timeout=30).json()["taxa_pct"] == v
            for bad in (21, -1, "abc"):
                assert requests.put(f"{API}/admin/baas", headers=admin_h, json={"taxa_pct": bad}, timeout=30).status_code == 422
            # office view reflects the fee
            requests.put(f"{API}/admin/baas", headers=admin_h, json={"taxa_pct": 4}, timeout=30)
            assert requests.get(f"{API}/office/conta-digital", headers=H, timeout=30).json()["taxa_pct"] == 4
        finally:
            r = requests.put(f"{API}/admin/baas", headers=admin_h, json={"taxa_pct": prev}, timeout=30)
            assert r.json()["taxa_pct"] == prev

    def test_non_admin_403(self):
        assert requests.get(f"{API}/admin/baas", headers=H, timeout=30).status_code == 403
        assert requests.put(f"{API}/admin/baas", headers=H, json={"taxa_pct": 1}, timeout=30).status_code == 403

    def test_unauth_401(self):
        assert requests.get(f"{API}/admin/baas", timeout=30).status_code == 401


# ---- Financeiro: charge guards (no Asaas call happens on these paths)
@pytest.fixture(scope="module")
def lancs():
    mk = lambda **b: requests.post(f"{API}/office/gestao/lancamentos", headers=H, json={"descricao": "TEST_lanc", "valor": 150.0, "vencimento": TOMORROW, **b}, timeout=30).json()["lanc_id"]
    ids = {"pago": mk(tipo="receber", pago=True), "pagar": mk(tipo="pagar"), "aberto": mk(tipo="receber"), "cob": mk(tipo="receber"), "wh": mk(tipo="receber")}
    yield ids
    db.gestao_lanc.delete_many({"office_id": OID, "lanc_id": {"$in": list(ids.values())}})
    db.baas_contas.delete_many({"office_id": OID})
    db.baas_transacoes.delete_many({"office_id": OID})


class TestCobrarGuards:
    def _c(self, lid, body=None):
        return requests.post(f"{API}/office/gestao/lancamentos/{lid}/cobrar", headers=H, json=body or {"forma": "PIX"}, timeout=30)

    def test_paid_409(self, lancs):
        r = self._c(lancs["pago"]); assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CD-17"

    def test_pagar_409(self, lancs):
        r = self._c(lancs["pagar"]); assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CD-17"

    def test_not_found_404(self):
        assert self._c("lc_TEST_nope").status_code == 404

    def test_bad_forma_422(self, lancs):
        assert self._c(lancs["aberto"], {"forma": "DINHEIRO"}).status_code == 422

    def test_no_account_with_doc_cd09(self, lancs):
        r = self._c(lancs["aberto"], {"forma": "PIX", "nome": "TEST Pagador", "cpfCnpj": "529.982.247-25"})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CD-09", r.text

    def test_approved_account_missing_doc_cd18(self, lancs):
        db.baas_contas.insert_one({"office_id": OID, "asaas_id": "acc_TEST_i390", "enc": secrets.token_bytes(40), "status": "APPROVED", "nome": "TEST"})
        try:
            r = self._c(lancs["aberto"])
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CD-18", r.text
        finally:
            db.baas_contas.delete_many({"office_id": OID, "asaas_id": "acc_TEST_i390"})

    def test_existing_cobranca_cd19(self, lancs):
        db.gestao_lanc.update_one({"lanc_id": lancs["cob"]}, {"$set": {"cobranca": {"asaas_id": "pay_TEST", "forma": "PIX", "status": "PENDING", "copia_cola": "000201", "link": "https://example.com"}}})
        r = self._c(lancs["cob"]); assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CD-19"

    def test_financeiro_returns_cobranca_baixa(self, lancs):
        rows = requests.get(f"{API}/office/gestao/financeiro", headers=H, params={"mes": TOMORROW[:7]}, timeout=30).json()["lancamentos"]
        m = {x["lanc_id"]: x for x in rows}
        assert m[lancs["cob"]]["cobranca"]["asaas_id"] == "pay_TEST" and "baixa" in m[lancs["cob"]]
        assert m[lancs["aberto"]]["cobranca"] is None

    def test_webhook_auto_baixa(self, lancs):
        if not WH_TOK:
            pytest.skip("no webhook token")
        pid = f"pay_TEST_{uuid.uuid4().hex[:8]}"
        db.gestao_lanc.update_one({"lanc_id": lancs["wh"]}, {"$set": {"cobranca": {"asaas_id": pid, "forma": "PIX", "status": "PENDING"}}})
        db.baas_transacoes.insert_one({"office_id": OID, "tipo": "COBRANCA", "asaas_id": pid, "lanc_id": lancs["wh"], "status": "PENDING", "valor": 150.0, "em": datetime.now(timezone.utc)})
        hh = {"asaas-access-token": WH_TOK}
        e1, e2 = f"evt_TEST_{uuid.uuid4().hex[:8]}", f"evt_TEST_{uuid.uuid4().hex[:8]}"
        try:
            r = requests.post(f"{API}/baas/webhooks", headers=hh, json={"id": e1, "event": "PAYMENT_OVERDUE", "payment": {"id": pid, "status": "OVERDUE"}}, timeout=30)
            assert r.status_code == 200
            l = db.gestao_lanc.find_one({"lanc_id": lancs["wh"]})
            assert l["pago_em"] is None and l["cobranca"]["status"] == "OVERDUE"
            r = requests.post(f"{API}/baas/webhooks", headers=hh, json={"id": e2, "event": "PAYMENT_RECEIVED", "payment": {"id": pid, "status": "RECEIVED", "paymentDate": "2026-12-18"}}, timeout=30)
            assert r.status_code == 200
            l = db.gestao_lanc.find_one({"lanc_id": lancs["wh"]})
            assert l["pago_em"] == "2026-12-18" and l["baixa"] == "conta_digital" and l["cobranca"]["status"] == "RECEIVED"
            rows = requests.get(f"{API}/office/gestao/financeiro", headers=H, params={"mes": "2026-12"}, timeout=30).json()["lancamentos"]
            x = [y for y in rows if y["lanc_id"] == lancs["wh"]][0]
            assert x["situacao"] == "pago" and x["baixa"] == "conta_digital"
        finally:
            db.baas_eventos.delete_many({"event_id": {"$in": [e1, e2]}})


# ---- Petição de cumprimento de sentença (DOCX)
@pytest.fixture(scope="module")
def cump():
    cid = requests.post(f"{API}/office/cumprimentos", headers=H, json={"titulo": "TEST_cump_i390"}, timeout=30).json()["cump_id"]
    yield cid
    requests.delete(f"{API}/office/cumprimentos/{cid}", headers=H, timeout=30)


def _txt(content):
    d = docx.Document(io.BytesIO(content))
    t = "\n".join(p.text for p in d.paragraphs)
    for tb in d.tables:
        for row in tb.rows:
            t += "\n" + " | ".join(c.text for c in row.cells)
    return t


class TestPeticao:
    def _calc(self, cid, body):
        r = requests.post(f"{API}/office/cumprimentos/{cid}/calcular", headers=H, json=body, timeout=90)
        assert r.status_code == 200, r.text
        return r.json()

    def _pet(self, cid):
        r = requests.get(f"{API}/office/cumprimentos/{cid}/peticao", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        assert "wordprocessingml" in r.headers["content-type"] and r.content[:2] == b"PK"
        assert "peticao_cumprimento_" in r.headers.get("content-disposition", "")
        return _txt(r.content)

    def test_409_before_calc(self, cump):
        r = requests.get(f"{API}/office/cumprimentos/{cump}/peticao", headers=H, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CS-09"

    def test_previdenciario(self, cump):
        res = self._calc(cump, {"tipo": "previdenciario", "modo": "renda", "rmi": 1412, "dib": "2021-03-10", "fim": "2022-08-20", "reajuste": "inss",
                                "decimo": True, "citacao": "2021-09-01", "sentenca": "2022-05-10", "honorarios_pct": 10})
        t = self._pet(cump)
        assert "CUMPRIMENTO DE SENTENÇA CONTRA A FAZENDA PÚBLICA" in t and "arts. 534 e 535" in t and "INSS" in t
        assert "TOTAL DA EXECUÇÃO" in t and "ANEXO – MEMÓRIA DE CÁLCULO" in t and "SISBAJUD" not in t
        for l in res["linhas"]:
            assert l["competencia"] in t
        n = sum(1 for ln in t.split("\n") if ln.split(" | ")[0].strip() in {l["competencia"] for l in res["linhas"]})
        assert n == len(res["linhas"]), (n, len(res["linhas"]))
        tg = f"{res['total_geral']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        assert tg in t

    def test_fazenda(self, cump):
        self._calc(cump, {"tipo": "fazenda", "modo": "valor", "valor": 5000, "data_base": "2019-06-01", "citacao": "2019-08-01"})
        t = self._pet(cump)
        assert "arts. 534 e 535" in t and "CONTRA A FAZENDA PÚBLICA" in t and "SISBAJUD" not in t

    def test_civel(self, cump):
        res = self._calc(cump, {"tipo": "civel", "modo": "valor", "valor": 10000, "data_base": "2022-01-15", "citacao": "2022-02-01",
                                "honorarios_pct": 10, "honorarios_base": "total", "multa_523": True, "honorarios_523": True})
        t = self._pet(cump)
        assert "arts. 513, 523 e 524" in t and "SISBAJUD" in t and "CONTRA A FAZENDA" not in t and "VARA CÍVEL" in t
        assert "Multa de 10%" in t and "TOTAL DA EXECUÇÃO" in t and "ANEXO – MEMÓRIA DE CÁLCULO" in t
        assert len(res["linhas"]) > 0

    def test_contabil_403(self, cump):
        d = json.load(open("/tmp/iter375.json"))["contabil"]
        r = requests.get(f"{API}/office/cumprimentos/{cump}/peticao", headers={"Authorization": f"Bearer {d['token']}", "X-Office-Id": d["office_id"]}, timeout=30)
        assert r.status_code == 403, r.text

    def test_unauth(self, cump):
        assert requests.get(f"{API}/office/cumprimentos/{cump}/peticao", timeout=30).status_code == 401
