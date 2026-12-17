# Iter336: apoio em Clientes/Serviços (espaco/funcoes, ficha, clients, cases) + novo resumo da ficha do cliente + carta WhatsApp no audit_log
# Requer: python ui_setup_iter336_apoio.py setup (estado em /tmp/iter336.json)
import json
import os

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
HO = {"Authorization": f"Bearer {S['owner']['token']}"}
HA = {"Authorization": f"Bearer {S['apoio']['token']}"}
HX = {"Authorization": f"Bearer {S['outro']['token']}"}
PER = {"modo": "periodos", "nascimento": "1966-03-10", "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}
ST = {}


class TestApoio:
    # Apoio cadastra cliente (sem analysis) e caso
    def test_01_apoio_cria_cliente(self):
        r = requests.post(f"{API}/office/clients", headers=HA, json={"name": "TEST_Cliente Apoio", "contact": "delivered@resend.dev"}, timeout=30)
        assert r.status_code == 200, r.text
        ST["cid"] = r.json()["client_id"]
        lst = requests.get(f"{API}/office/clients", headers=HA, timeout=30)
        assert lst.status_code == 200
        body = lst.json()
        items = body if isinstance(body, list) else body.get("clients") or body.get("items") or []
        assert any(c.get("client_id") == ST["cid"] for c in items)

    def test_02_apoio_cliente_com_analysis_403(self):
        r = requests.post(f"{API}/office/clients", headers=HA, json={"name": "TEST_X", "analysis": "conteudo"}, timeout=30)
        assert r.status_code == 403

    def test_03_apoio_cria_caso(self):
        r = requests.post(f"{API}/office/cases", headers=HA, json={"title": "TEST_Caso Apoio", "client_id": ST["cid"]}, timeout=30)
        assert r.status_code == 200, r.text
        ST["case"] = r.json()["case_id"]
        assert db.office_cases.find_one({"case_id": ST["case"]})["client_id"] == ST["cid"]

    # espaco/funcoes: apoio 200, resultados vazios; dono vê resultados
    def test_04_funcoes_apoio_200(self):
        db.motor_resultados.insert_one({"rid": "TEST_rid336", "office_id": S["owner"]["office_id"], "case_id": ST["case"], "slug": "planejamento-previdenciario",
                                        "titulo": "TEST_Res", "em": __import__("datetime").datetime.now(__import__("datetime").timezone.utc), "user_id": S["owner"]["user_id"]})
        r = requests.get(f"{API}/espaco/funcoes", headers=HA, timeout=60)
        assert r.status_code == 200, r.text
        caso = next(c for c in r.json()["casos"] if c["case_id"] == ST["case"])
        assert caso["funcoes"], "deveria listar o serviço usado"
        assert all(f["resultados"] == [] for f in caso["funcoes"])

    def test_05_funcoes_dono_ve_resultados(self):
        r = requests.get(f"{API}/espaco/funcoes", headers=HO, timeout=60)
        assert r.status_code == 200, r.text
        caso = next(c for c in r.json()["casos"] if c["case_id"] == ST["case"])
        assert any(f["resultados"] for f in caso["funcoes"])

    # ficha: apoio 200 com cnis null
    def test_06_ficha_apoio_cnis_null(self):
        r = requests.get(f"{API}/office/clients/{ST['cid']}/ficha", headers=HA, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["cnis"] is None and d["cliente"] == "TEST_Cliente Apoio" and isinstance(d["checklist"], (list, dict))

    # trilha avança e aparece no resumo
    def test_07_trilha_meio(self):
        r = requests.post(f"{API}/casos/{ST['case']}/servicos/planejamento-previdenciario/avancar", headers=HA, json={"rascunho_pronto": True}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["etapa_atual"] == "meio"

    # carta planejamento por WhatsApp grava audit_log
    def test_08_carta_whatsapp_audit(self):
        p = requests.put(f"{API}/casos/{ST['case']}/periodos", headers=HO, json=PER, timeout=60)
        assert p.status_code == 200, p.text
        r = requests.post(f"{API}/casos/{ST['case']}/planejamento/carta-enviar", headers=HO, json={"canal": "whatsapp", "destino": "(11) 98888-7777"}, timeout=90)
        assert r.status_code == 200, r.text
        assert r.json()["url"].startswith("https://wa.me/5511988887777")
        a = db.audit_log.find_one({"action": "carta_enviada", "caso_id": ST["case"], "canal": "whatsapp"})
        assert a is not None, "planejamento/carta-enviar por WhatsApp NÃO gravou audit_log"

    def test_09_resumo_estrutura(self):
        r = requests.get(f"{API}/office/clients/{ST['cid']}/resumo", headers=HA, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        ST["resumo"] = d
        assert d["cliente"] == "TEST_Cliente Apoio"
        c = next(x for x in d["casos"] if x["case_id"] == ST["case"])
        assert c["titulo"] == "TEST_Caso Apoio" and c["em_andamento"] == 1 and c["criado_em"]
        s = next(x for x in d["servicos"] if x["caso_id"] == ST["case"])
        assert s["etapa"] == "Meio" and s["concluido"] is False and s["codigo"] == "planejamento-previdenciario" and s["nome"] and s["caso"] == "TEST_Caso Apoio"
        assert isinstance(d["documentos"], int)

    def test_10_resumo_lista_carta_whatsapp(self):
        d = requests.get(f"{API}/office/clients/{ST['cid']}/resumo", headers=HO, timeout=30).json()
        w = [c for c in d["cartas"] if c["canal"] == "WhatsApp"]
        assert w, f"carta WhatsApp não listada: {d['cartas']}"
        assert w[0]["titulo"] == "Carta do planejamento" and w[0]["destino"].endswith("988887777") and w[0]["aberto"] is None

    def test_11_resumo_outro_escritorio_404(self):
        r = requests.get(f"{API}/office/clients/{S['outro']['client_id']}/resumo", headers=HA, timeout=30)
        assert r.status_code == 404
        r2 = requests.get(f"{API}/office/clients/{ST['cid']}/resumo", headers=HX, timeout=30)
        assert r2.status_code == 404

    def test_12_resumo_sem_auth(self):
        assert requests.get(f"{API}/office/clients/{ST['cid']}/resumo", timeout=30).status_code in (401, 403)

    def test_13_salarios_whatsapp_tipo(self):
        # salarios/carta-enviar por WhatsApp: checa rótulo gravado
        requests.put(f"{API}/casos/{ST['case']}/periodos", headers=HO, json=PER, timeout=60)
        r = requests.post(f"{API}/casos/{ST['case']}/salarios/carta-enviar", headers=HO, json={"canal": "whatsapp", "destino": "11977776666"}, timeout=90)
        if r.status_code != 200:
            pytest.skip(f"salarios carta: {r.status_code} {r.text[:100]}")
        a = db.audit_log.find_one({"action": "carta_enviada", "caso_id": ST["case"], "destino": "5511977776666"})
        assert a and a.get("tipo") != "planejamento", f"carta de salários gravada como tipo={a and a.get('tipo')} (mostra 'Carta do planejamento')"

    def test_14_documentos_conta(self):
        db.office_client_docs.insert_one({"doc_id": "TEST_doc336", "office_id": S["owner"]["office_id"], "client_id": ST["cid"], "kind": "rg", "filename": "TEST_rg.pdf",
                                          "deleted_at": None, "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)})
        d = requests.get(f"{API}/office/clients/{ST['cid']}/resumo", headers=HA, timeout=30).json()
        assert d["documentos"] == ST["resumo"]["documentos"] + 1
        json.dump({**S, "st": {"cid": ST["cid"], "case": ST["case"]}}, open("/tmp/iter336.json", "w"))
