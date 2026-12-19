# Iter392: Acertos da Conta Digital (conferência, fechamento, PDF, saque automático) + Admin contas/bloqueio.
# Usa o escritório TEST_ criado por tests/ui_setup_iter336_apoio.py (/tmp/iter336.json) e uma baas_contas FALSA
# (chave cifrada "fake": o Asaas real responde 401 -> CD-01 422, sem efeito). Nada de subconta/transferência real.
import json
import os
import hashlib
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
OID = ST["owner"]["office_id"]
H_OWN = {"Authorization": f"Bearer {ST['owner']['token']}"}
H_APO = {"Authorization": f"Bearer {ST['apoio']['token']}"}
SAQ = {"frequencia": "semanal", "dia": 3, "manter": 100, "minimo": 50, "pixTipo": "CPF", "pixChave": "529.982.247-25"}


def _enc(oid):
    k = AESGCM(hashlib.sha256(("fin-asaas:" + os.environ["JWT_SECRET"]).encode()).digest())
    n = os.urandom(12)
    return n + k.encrypt(n, b"fake", ("baas:" + oid).encode())


@pytest.fixture(scope="module", autouse=True)
def conta_fake():
    db.baas_contas.delete_many({"office_id": OID})
    db.baas_fechamentos.delete_many({"office_id": OID})
    db.baas_contas.insert_one({"office_id": OID, "enc": _enc(OID), "status": "APPROVED", "nome": "TEST_i373 Titular", "tipo": "PF",
                               "aberta_em": datetime.now(timezone.utc)})
    db.baas_fechamentos.insert_one({"office_id": OID, "mes": "2026-11", "gerado_em": datetime.now(timezone.utc), "fechado": True, "cobrancas_pagas": 1,
                                    "recebido_bruto": 100.0, "recebido_liquido": 98.0, "taxa_plataforma": 1.96, "tarifas_asaas": 1.99, "entradas": 98.0,
                                    "saidas": 1.99, "transferencias": 0, "transferido": 0, "saques_automaticos": 0, "saldo_final": 96.01,
                                    "movimentos": [{"data": "2026-11-10", "descricao": "TEST_ Cobrança recebida", "valor": 98, "saldo": 98}]})
    yield
    for c in ("baas_contas", "baas_fechamentos", "baas_conciliacoes", "baas_previas", "baas_transacoes"):
        db[c].delete_many({"office_id": OID})


@pytest.fixture(scope="module")
def H_ADM():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


class TestAcertosOwner:
    def test_acertos_get_owner(self):
        r = requests.get(f"{BASE}/office/conta-digital/acertos", headers=H_OWN, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["conciliacao"] is None and d["saque"] is None
        assert [f["mes"] for f in d["fechamentos"]] == ["2026-11"] and "movimentos" not in d["fechamentos"][0]

    def test_acertos_forbidden_for_apoio(self):
        for m, p in (("GET", "/acertos"), ("POST", "/conciliar"), ("POST", "/fechamentos/2026-11"), ("POST", "/fechamentos/2026-11/pdf-link"), ("DELETE", "/saque-auto")):
            r = requests.request(m, f"{BASE}/office/conta-digital{p}", headers=H_APO, timeout=30)
            assert r.status_code == 403, (m, p, r.status_code, r.text)

    def test_unauth_401(self):
        r = requests.get(f"{BASE}/office/conta-digital/acertos", timeout=30)
        assert r.status_code == 401

    @pytest.mark.parametrize("mes", ["2026-13", "abc", "2099-01", "2023-12", "2026-1"])
    def test_fechamento_mes_invalido(self, mes):
        r = requests.post(f"{BASE}/office/conta-digital/fechamentos/{mes}", headers=H_OWN, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CD-22", r.text

    def test_fechamento_fake_key_asaas_recusa(self):
        r = requests.post(f"{BASE}/office/conta-digital/fechamentos/2026-10", headers=H_OWN, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CD-01", r.text

    def test_conciliar_fake_key(self):
        r = requests.post(f"{BASE}/office/conta-digital/conciliar", headers=H_OWN, timeout=60)
        print("conciliar", r.status_code, r.text[:200])
        assert r.status_code in (422, 502) and r.json()["detail"]["codigo"] in ("CD-01", "CD-00")

    def test_pdf_link_and_pdf(self):
        r = requests.post(f"{BASE}/office/conta-digital/fechamentos/2026-11/pdf-link", headers=H_OWN, timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/baas-fechamento/pdf/")
        p = requests.get(BASE[:-4] + url, timeout=60)
        assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"

    def test_pdf_link_404_sem_fechamento(self):
        r = requests.post(f"{BASE}/office/conta-digital/fechamentos/2026-09/pdf-link", headers=H_OWN, timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CD-23"

    def test_pdf_ticket_invalido(self):
        r = requests.get(f"{BASE}/baas-fechamento/pdf/invalido.ticket.x", timeout=30)
        assert r.status_code == 401


class TestSaqueAuto:
    def test_previa_confirm_once_then_410(self):
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json=SAQ, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "quarta-feira" in d["resumo"] and "52998224725" in d["resumo"]
        c1 = requests.post(f"{BASE}/office/conta-digital/saque-auto", headers=H_OWN, json={"codigo": d["codigo"]}, timeout=30)
        assert c1.status_code == 200 and c1.json()["ok"] is True
        c2 = requests.post(f"{BASE}/office/conta-digital/saque-auto", headers=H_OWN, json={"codigo": d["codigo"]}, timeout=30)
        assert c2.status_code == 410 and c2.json()["detail"]["codigo"] == "CD-16"
        g = requests.get(f"{BASE}/office/conta-digital/acertos", headers=H_OWN, timeout=30).json()
        assert g["saque"]["ativo"] is True and g["saque"]["pixChave"] == "52998224725" and g["saque"]["dia"] == 3

    def test_previa_validacoes(self):
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json={**SAQ, "dia": 9}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json={**SAQ, "minimo": 5}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json={**SAQ, "frequencia": "anual"}, timeout=30)
        assert r.status_code == 422

    @pytest.mark.parametrize("freq,dia,esperado", [("mensal", 15, "Todo dia 15"), ("mensal", 28, "Todo dia 28"), ("diaria", 20, "Todo dia,"), ("semanal", 7, "Todo domingo")])
    def test_previa_mensal_diaria_dia_alto(self, freq, dia, esperado):
        # regressão iter392: mensal/diária com dia > 7 dava 500 (IndexError no nome do dia da semana)
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json={**SAQ, "frequencia": freq, "dia": dia}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["resumo"].startswith(esperado), r.json()["resumo"]

    def test_previa_apoio_403(self):
        r = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_APO, json=SAQ, timeout=30)
        assert r.status_code == 403

    def test_desligar(self):
        r = requests.delete(f"{BASE}/office/conta-digital/saque-auto", headers=H_OWN, timeout=30)
        assert r.status_code == 200
        g = requests.get(f"{BASE}/office/conta-digital/acertos", headers=H_OWN, timeout=30).json()
        assert g["saque"]["ativo"] is False


class TestAdminBaas:
    def test_admin_endpoints_need_admin(self):
        for m, p in (("GET", "/admin/baas/contas"), ("GET", "/admin/baas/conciliacoes"), ("POST", "/admin/baas/conciliar")):
            assert requests.request(m, BASE + p, timeout=30).status_code == 401, p
            assert requests.request(m, BASE + p, headers=H_OWN, timeout=30).status_code == 403, p
        r = requests.post(f"{BASE}/admin/baas/contas/{OID}/bloqueio", headers=H_OWN, json={"bloquear": True, "motivo": "x teste"}, timeout=30)
        assert r.status_code == 403

    def test_admin_lista(self, H_ADM):
        r = requests.get(f"{BASE}/admin/baas/contas", headers=H_ADM, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        me = [c for c in d["contas"] if c["office_id"] == OID]
        assert me and me[0]["status"] == "APPROVED" and me[0]["escritorio"] == "TEST_i336 Escritorio" and me[0]["saldo"] is None
        for k in ("saldo_total", "aprovadas", "bloqueadas", "com_divergencia"):
            assert k in d

    def test_admin_bloqueio_validacoes(self, H_ADM):
        r = requests.post(f"{BASE}/admin/baas/contas/{OID}/bloqueio", headers=H_ADM, json={"bloquear": True, "motivo": " "}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CD-25"
        r = requests.post(f"{BASE}/admin/baas/contas/of_TEST_naoexiste/bloqueio", headers=H_ADM, json={"bloquear": True, "motivo": "teste ok"}, timeout=30)
        assert r.status_code == 404

    def test_bloqueio_423_e_desbloqueio(self, H_ADM):
        r = requests.post(f"{BASE}/admin/baas/contas/{OID}/bloqueio", headers=H_ADM, json={"bloquear": True, "motivo": "TEST_ suspeita de fraude"}, timeout=30)
        assert r.status_code == 200 and r.json()["bloqueada"] is True
        g = requests.get(f"{BASE}/office/conta-digital", headers=H_OWN, timeout=60)
        print("GET conta-digital", g.status_code, g.text[:300])
        assert g.status_code == 200
        txt = json.dumps(g.json())
        assert '"bloqueada": true' in txt and "TEST_ suspeita de fraude" in txt
        cob = {"nome": "TEST_ Pagador", "cpfCnpj": "52998224725", "forma": "PIX", "valor": 10, "vencimento": datetime.now().date().isoformat()}
        calls = [("POST", "/office/conta-digital/cobrancas", cob),
                 ("POST", "/office/conta-digital/saque-auto/previa", SAQ),
                 ("POST", "/office/conta-digital/conciliar", None),
                 ("POST", "/office/conta-digital/pix-chave", None)]
        for m, p, b in calls:
            x = requests.request(m, BASE + p, headers=H_OWN, json=b, timeout=30)
            print(p, x.status_code, x.text[:150])
            assert x.status_code == 423 and x.json()["detail"]["codigo"] == "CD-20", (p, x.status_code, x.text)
        lst = requests.get(f"{BASE}/admin/baas/contas?saldo=false", headers=H_ADM, timeout=30).json()
        me = [c for c in lst["contas"] if c["office_id"] == OID][0]
        assert me["bloqueada"] is True and me["bloqueio_motivo"] == "TEST_ suspeita de fraude" and lst["bloqueadas"] >= 1
        r = requests.post(f"{BASE}/admin/baas/contas/{OID}/bloqueio", headers=H_ADM, json={"bloquear": False}, timeout=30)
        assert r.status_code == 200 and r.json()["bloqueada"] is False
        x = requests.post(f"{BASE}/office/conta-digital/saque-auto/previa", headers=H_OWN, json=SAQ, timeout=30)
        assert x.status_code == 200

    def test_admin_conciliacoes_and_conciliar(self, H_ADM):
        r = requests.get(f"{BASE}/admin/baas/conciliacoes", headers=H_ADM, timeout=30)
        assert r.status_code == 200 and isinstance(r.json(), list)
        r = requests.post(f"{BASE}/admin/baas/conciliar", headers=H_ADM, timeout=30)
        assert r.status_code == 200 and r.json()["contas"] >= 1
