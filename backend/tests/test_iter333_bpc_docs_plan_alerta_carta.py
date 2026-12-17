# Iter333: BPC com documentos (lista/enviado/PDF), alerta do planejamento (alvo + aviso 3 meses) e carta do planejamento (WhatsApp/e-mail)
# Requer: python3 /app/test_reports/scripts_iter331/setup_iter331.py setup (grava /tmp/ui_iter327.json)
import io
import json
import os
from datetime import date, timedelta
from urllib.parse import unquote

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from pypdf import PdfReader

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/ui_iter327.json"))
H_CONS = {"Authorization": f"Bearer {ST['cons']['token']}"}
H_ESC = {"Authorization": f"Bearer {ST['esc']['token']}", "X-Office-Id": ST["esc"]["office_id"]}
H_CONT = {"Authorization": f"Bearer {ST['cont']['token']}", "X-Office-Id": ST["cont"]["office_id"]}
ESC, CONT = ST["esc"]["case_id"], ST["cont"]["case_id"]
UID = ST["cons"]["user_id"]
PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
# homem que faz 65 anos daqui a ~2 meses, 36 anos de períodos
NASC = "1962-02-17"
PER = {"modo": "periodos", "nascimento": NASC, "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}


def kinds(o):
    return [d["kind"] for d in o["avaliacao"]["documentos"]]


def env(o):
    return {d["kind"]: d["enviado"] for d in o["avaliacao"]["documentos"]}


def up(caso, h, kind):
    return requests.post(f"{API}/casos/{caso}/documentos", headers=h, files={"file": (f"TEST_{kind}.pdf", PDF_BYTES, "application/pdf")}, data={"kind": kind}, timeout=60)


# ---------------- BPC: documentos
class TestBpcDocumentos:
    def test_idoso_sem_gastos_lista_base(self):
        r = requests.get(f"{API}/casos/meu-caso/bpc", headers=H_CONS, timeout=30)
        assert r.status_code == 200, r.text
        o = r.json()
        assert kinds(o) == ["rg_cpf", "residencia", "cadunico", "renda"], kinds(o)
        assert all(isinstance(d["titulo"], str) and d["titulo"] for d in o["avaliacao"]["documentos"])
        assert not any(env(o).values()), env(o)

    def test_deficiencia_e_gastos_acrescentam(self):
        b = {"nascimento": "1980-01-01", "condicao": "deficiencia", "deficiencia": {"longo_prazo": True, "laudos": True},
             "gastos": [{"categoria": "remedio", "descricao": "TEST_remedio", "valor": 100, "sus": False}]}
        r = requests.put(f"{API}/casos/meu-caso/bpc", headers=H_CONS, json=b, timeout=30)
        assert r.status_code == 200, r.text
        assert kinds(r.json()) == ["rg_cpf", "residencia", "cadunico", "renda", "laudos", "receitas"], kinds(r.json())

    def test_consumidor_anexa_e_vira_enviado(self):
        for k in ("cadunico", "laudos", "receitas", "rg"):
            r = up("meu-caso", H_CONS, k)
            assert r.status_code == 200, (k, r.status_code, r.text[:300])
        o = requests.get(f"{API}/casos/meu-caso/bpc", headers=H_CONS, timeout=30).json()
        e = env(o)
        assert e["cadunico"] and e["laudos"] and e["receitas"] and e["rg_cpf"], e
        assert not e["residencia"] and not e["renda"], e

    def test_pdf_bpc_enviado_falta(self):
        r = requests.post(f"{API}/casos/meu-caso/bpc/relatorio-link", headers=H_CONS, timeout=30)
        assert r.status_code == 200, r.text
        p = requests.get(API[:-4] + r.json()["url"], timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.status_code
        txt = " ".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages)
        assert "Enviado:" in txt and "Falta:" in txt, txt[-600:]

    def test_escritorio_anexa_cadunico_renda_receitas(self):
        b = {"condicao": "idoso", "nascimento": "1955-01-01", "gastos": [{"categoria": "remedio", "descricao": "TEST_r", "valor": 50, "sus": False}]}
        r = requests.put(f"{API}/casos/{ESC}/bpc", headers=H_ESC, json=b, timeout=30)
        assert r.status_code == 200, r.text
        assert kinds(r.json()) == ["rg_cpf", "residencia", "cadunico", "renda", "receitas"]
        for k in ("cadunico", "renda", "receitas"):
            u = up(ESC, H_ESC, k)
            assert u.status_code == 200, (k, u.status_code, u.text[:300])
        e = env(requests.get(f"{API}/casos/{ESC}/bpc", headers=H_ESC, timeout=30).json())
        assert e["cadunico"] and e["renda"] and e["receitas"] and not e["rg_cpf"], e

    def test_escritorio_kind_invalido_cd03(self):
        u = up(ESC, H_ESC, "bogus_kind")
        assert u.status_code == 422 and u.json()["detail"]["codigo"] == "CD-03", u.text


# ---------------- Planejamento: alvo + alerta
class TestPlanAlvo:
    @pytest.fixture(scope="class", autouse=True)
    def per(self):
        r = requests.put(f"{API}/casos/meu-caso/periodos", headers=H_CONS, json=PER, timeout=60)
        assert r.status_code == 200, r.text
        db.notifications.delete_many({"user_id": UID, "title": "Aposentadoria se aproximando"})
        yield

    def _plan(self):
        return requests.get(f"{API}/casos/meu-caso/planejamento", headers=H_CONS, timeout=90).json()

    def test_pl03_regra_inexistente(self):
        r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H_CONS, json={"cenario": "parar", "regra": "TEST_regra"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PL-03", r.text

    def test_ct02_email_invalido(self):
        r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H_CONS, json={"cenario": "parar", "regra": "Regra dos pontos", "email": "nao-e-email"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CT-02", r.text

    def test_alvo_distante_sem_aviso(self):
        r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H_CONS, json={"cenario": "parar", "regra": "Regra dos pontos", "email": "TEST_alvo@exemplo.com"}, timeout=90)
        assert r.status_code == 200, r.text
        a = r.json()["alvo"]
        assert a["regra"] == "Regra dos pontos" and a["cenario"] == "parar" and a["email"] == "test_alvo@exemplo.com" and a["avisado_em"] is None, a
        assert self._plan()["alvo"]["regra"] == "Regra dos pontos"
        assert db.notifications.count_documents({"user_id": UID, "title": "Aposentadoria se aproximando"}) == 0

    def test_alvo_proximo_dispara_uma_vez(self):
        r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", headers=H_CONS, json={"cenario": "parar", "regra": "Aposentadoria por idade", "email": "TEST_alvo@exemplo.com"}, timeout=90)
        assert r.status_code == 200, r.text
        a = r.json()["alvo"]
        assert a["regra"] == "Aposentadoria por idade" and a["avisado_em"], a
        ns = list(db.notifications.find({"user_id": UID, "title": "Aposentadoria se aproximando"}, {"_id": 0}))
        assert len(ns) == 1, ns
        assert "Aposentadoria por idade" in ns[0]["body"], ns[0]
        raw = db.casos_planejamento.find_one({"chave": f"u:{UID}", "caso_id": "meu-caso"}, {"_id": 0, "alvo": 1})
        print("email_enviado:", raw["alvo"].get("email_enviado"))
        # GETs seguintes não repetem
        self._plan(); self._plan()
        assert db.notifications.count_documents({"user_id": UID, "title": "Aposentadoria se aproximando"}) == 1

    def test_delete_alvo(self):
        r = requests.delete(f"{API}/casos/meu-caso/planejamento/alvo", headers=H_CONS, timeout=90)
        assert r.status_code == 200 and r.json()["alvo"] is None, r.text
        assert self._plan()["alvo"] is None

    def test_alvo_sem_auth_401(self):
        r = requests.put(f"{API}/casos/meu-caso/planejamento/alvo", json={"cenario": "parar", "regra": "Aposentadoria por idade"}, timeout=30)
        assert r.status_code == 401, r.status_code


# ---------------- Planejamento: carta
class TestPlanCarta:
    @pytest.fixture(scope="class", autouse=True)
    def per(self):
        requests.put(f"{API}/casos/meu-caso/periodos", headers=H_CONS, json=PER, timeout=60)
        yield

    def test_whatsapp_url_e_pdf(self):
        r = requests.post(f"{API}/casos/meu-caso/planejamento/carta-enviar", headers=H_CONS, json={"canal": "whatsapp", "destino": "(11) 98888-7777"}, timeout=90)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("https://wa.me/5511988887777?text="), url
        txt = unquote(url.split("text=", 1)[1])
        assert "Melhor cenário" in txt and "/api/planejamento/pdf/" in txt, txt
        link = txt.split("Relatório completo: ", 1)[1].split(" ")[0]
        assert link.startswith(os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")), link
        p = requests.get(link, timeout=90)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.status_code

    def test_whatsapp_curto_ct01(self):
        r = requests.post(f"{API}/casos/meu-caso/planejamento/carta-enviar", headers=H_CONS, json={"canal": "whatsapp", "destino": "12345"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CT-01", r.text

    def test_email_invalido_ct02(self):
        r = requests.post(f"{API}/casos/meu-caso/planejamento/carta-enviar", headers=H_CONS, json={"canal": "email", "destino": "invalido@x"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CT-02", r.text

    def test_email_real_exemplo(self):
        r = requests.post(f"{API}/casos/meu-caso/planejamento/carta-enviar", headers=H_CONS,
                          json={"canal": "email", "destino": "TEST_carta@exemplo.com", "to": "x@evil.com", "html": "<b>x</b>", "subject": "x"}, timeout=90)
        assert r.status_code == 200 and r.json() == {"ok": True, "canal": "email"}, r.text

    def test_sem_dados_pl02(self):
        r = requests.post(f"{API}/casos/{CONT}/planejamento/carta-enviar", headers=H_CONT, json={"canal": "whatsapp", "destino": "11988887777"}, timeout=60)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PL-02", r.text

    def test_sem_auth_401(self):
        r = requests.post(f"{API}/casos/meu-caso/planejamento/carta-enviar", json={"canal": "whatsapp", "destino": "11988887777"}, timeout=30)
        assert r.status_code == 401, r.status_code

    def test_ticket_invalido_401(self):
        r = requests.get(f"{API}/planejamento/pdf/abc.def.ghi", timeout=30)
        assert r.status_code == 401, r.status_code
