"""Iter398: funções personalizadas, portal do funcionário, agenda de pagamentos, classificação de arquivos do WhatsApp.
Requer: python tests/ui_setup_iter336_apoio.py setup  (tokens em /tmp/iter336.json)."""
import json, os, uuid
from datetime import datetime, timezone
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CFG = json.load(open('/tmp/iter336.json'))
OWNER, APOIO, OUTRO = CFG['owner'], CFG['apoio'], CFG['outro']
OID = OWNER['office_id']


def H(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


HO, HA, HX = H(OWNER['token']), H(APOIO['token']), H(OUTRO['token'])


# ---- Funções personalizadas + enforcement
class TestFuncoesPersonalizadas:
    fid = None

    @classmethod
    def teardown_class(cls):
        DB.offices.update_one({"office_id": OID}, {"$pull": {"funcoes_custom": {"nome": {"$regex": "^TEST_"}}}})
        DB.office_members.update_one({"office_id": OID, "email": APOIO['email']}, {"$unset": {"funcao_id": ""}, "$set": {"role": "apoio"}})

    def test_01_funcoes_shape(self):
        r = requests.get(f"{BASE_URL}/api/office/funcoes", headers=HO)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["papel"] == "proprietario" and isinstance(d["personalizadas"], list)

    def test_02_apoio_cannot_create(self):
        r = requests.post(f"{BASE_URL}/api/office/funcoes-personalizadas", headers=HA, json={"nome": "TEST_X", "papel": "apoio", "areas": []})
        assert r.status_code == 403

    def test_03_validation(self):
        r = requests.post(f"{BASE_URL}/api/office/funcoes-personalizadas", headers=HO, json={"nome": "TEST_X", "papel": "proprietario", "areas": []})
        assert r.status_code == 422
        r = requests.post(f"{BASE_URL}/api/office/funcoes-personalizadas", headers=HO, json={"nome": "TEST_X", "papel": "apoio", "areas": ["xx"]})
        assert r.status_code == 422

    def test_04_create_and_dup(self):
        r = requests.post(f"{BASE_URL}/api/office/funcoes-personalizadas", headers=HO, json={"nome": "TEST_Recepcao", "papel": "apoio", "areas": ["agenda"]})
        assert r.status_code == 200, r.text
        fc = r.json()
        assert fc["id"].startswith("fc_") and fc["areas"] == ["agenda"] and fc["papel"] == "apoio"
        TestFuncoesPersonalizadas.fid = fc["id"]
        r = requests.post(f"{BASE_URL}/api/office/funcoes-personalizadas", headers=HO, json={"nome": "test_recepcao", "papel": "advogado", "areas": []})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PF-03"
        g = requests.get(f"{BASE_URL}/api/office/funcoes", headers=HO).json()
        assert any(x["id"] == fc["id"] for x in g["personalizadas"])

    def test_05_assign_member(self):
        r = requests.put(f"{BASE_URL}/api/office/members/{APOIO['email']}/funcao", headers=HO, json={"funcao_id": self.fid})
        assert r.status_code == 200, r.text
        r = requests.put(f"{BASE_URL}/api/office/members/{APOIO['email']}/funcao", headers=HO, json={"funcao_id": "fc_nao_existe"})
        assert r.status_code == 404
        r = requests.put(f"{BASE_URL}/api/office/members/naoexiste@x.com/funcao", headers=HO, json={"funcao_id": self.fid})
        assert r.status_code == 404
        m = requests.get(f"{BASE_URL}/api/office/members", headers=HA).json()
        assert m["areas"] == ["agenda"], m.get("areas")
        assert requests.get(f"{BASE_URL}/api/office/funcoes", headers=HA).json()["minhas"] == ["agenda"]

    def test_06_enforcement(self):
        r = requests.get(f"{BASE_URL}/api/office/crm/funil", headers=HA)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "PF-01", r.text
        r = requests.get(f"{BASE_URL}/api/office/fornecedores", headers=HA)
        assert r.status_code == 403
        r = requests.get(f"{BASE_URL}/api/office/agenda", headers=HA)
        assert r.status_code == 200, r.text

    def test_07_edit_propagates_role(self):
        r = requests.put(f"{BASE_URL}/api/office/funcoes-personalizadas/{self.fid}", headers=HO,
                         json={"nome": "TEST_Financeiro", "papel": "advogado", "areas": ["agenda", "fornecedores", "financeiro"]})
        assert r.status_code == 200, r.text
        mem = DB.office_members.find_one({"office_id": OID, "email": APOIO['email']})
        assert mem["role"] == "advogado" and mem["funcao_id"] == self.fid
        assert requests.get(f"{BASE_URL}/api/office/fornecedores", headers=HA).status_code == 200
        r = requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-12", headers=HA)
        assert r.status_code == 200, r.text
        assert requests.get(f"{BASE_URL}/api/office/crm/funil", headers=HA).status_code == 403
        r = requests.put(f"{BASE_URL}/api/office/funcoes-personalizadas/fc_nope", headers=HO, json={"nome": "TEST_Y", "papel": "apoio", "areas": []})
        assert r.status_code == 404

    def test_08_delete_unsets(self):
        r = requests.delete(f"{BASE_URL}/api/office/funcoes-personalizadas/{self.fid}", headers=HO)
        assert r.status_code == 200
        mem = DB.office_members.find_one({"office_id": OID, "email": APOIO['email']})
        assert "funcao_id" not in mem
        g = requests.get(f"{BASE_URL}/api/office/funcoes", headers=HO).json()
        assert all(x["id"] != self.fid for x in g["personalizadas"])
        # restore to apoio for other tests
        DB.office_members.update_one({"office_id": OID, "email": APOIO['email']}, {"$set": {"role": "apoio"}})


# ---- Agenda de pagamentos
class TestAgendaPagamentos:
    pag = f"TEST_pg_{uuid.uuid4().hex[:6]}"

    @classmethod
    def setup_class(cls):
        DB.forn_pagamentos.insert_one({"office_id": OID, "pag_id": cls.pag, "forn_id": "fn_TEST", "fornecedor": "TEST_Forn", "descricao": "Aluguel", "valor": 150.5,
                                       "vencimento": "2026-12-10", "status": "pendente", "recorrente": True, "avisado": True})

    @classmethod
    def teardown_class(cls):
        DB.forn_pagamentos.delete_one({"pag_id": cls.pag})

    def test_owner_month(self):
        r = requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-12", headers=HO)
        assert r.status_code == 200, r.text
        d = r.json()
        it = next(x for x in d["itens"] if x.get("pag_id") == self.pag)
        assert it["data"] == "2026-12-10" and it["status"] == "a_confirmar" and it["tipo"] == "fornecedor" and "mensal" in it["detalhe"]
        assert d["a_sair"] >= 150.5 and "saldo" in d and d["mes"] == "2026-12"

    def test_other_month_empty(self):
        d = requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-11", headers=HO).json()
        assert all(x.get("pag_id") != self.pag for x in d["itens"])

    def test_bad_mes_and_apoio(self):
        assert requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-1", headers=HO).status_code == 422
        assert requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-12", headers=HA).status_code == 403
        assert requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-12").status_code in (401, 403)


# ---- Portal do funcionário
def _cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        d = (sum(v * (len(n) + 1 - i) for i, v in enumerate(n)) * 10) % 11
        n.append(d if d < 10 else 0)
    return "".join(map(str, n))


CPF = _cpf()


class TestPortal:
    emp, func = f"TEST_emp_{uuid.uuid4().hex[:6]}", f"TEST_f_{uuid.uuid4().hex[:6]}"

    @classmethod
    def setup_class(cls):
        import sys
        sys.path.insert(0, '/app/backend')
        import folha as _fp  # noqa
        DB.users.update_one({"user_id": APOIO["user_id"]}, {"$set": {"cpf": CPF}})
        DB.folha_empresas.insert_one({"office_id": OID, "empresa_id": cls.emp, "razao": "TEST_Empresa", "regime": "simples", "pagamento_auto": {"ativo": True, "dia": 5}})
        f = {"office_id": OID, "empresa_id": cls.emp, "func_id": cls.func, "nome": "TEST_Ana", "email": APOIO["email"], "cpf": f"{CPF[:3]}.{CPF[3:6]}.{CPF[6:9]}-{CPF[9:]}", "admissao": "2024-02-01", "salario": 3000, "ativo": True}
        DB.folha_funcionarios.insert_one(dict(f))
        res = _fp.calcular_folha({"razao": "TEST_Empresa", "regime": "simples"}, [f], {}, "2026-11")
        DB.folha_competencias.insert_one({"office_id": OID, "empresa_id": cls.emp, "competencia": "2026-11", "status": "fechada", "resultado": res})

    @classmethod
    def teardown_class(cls):
        DB.users.update_one({"user_id": APOIO["user_id"]}, {"$unset": {"cpf": ""}})
        for c in ("folha_empresas", "folha_funcionarios", "folha_competencias", "portal_pedidos"):
            DB[c].delete_many({"office_id": OID, "empresa_id": cls.emp})

    def test_list(self):
        r = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HA)
        assert r.status_code == 200, r.text
        v = next(x for x in r.json()["vinculos"] if x["func_id"] == self.func)
        assert v["empresa"] == "TEST_Empresa" and v["contracheques"][0]["competencia"] == "2026-11" and v["informes"] == [2026]
        assert v["ferias"] is not None

    def test_pdfs_owner(self):
        r = requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/contracheque/2026-11", headers=HA)
        assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:200]
        r = requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/informe/2026", headers=HA)
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        assert requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/contracheque/2026-10", headers=HA).status_code == 404

    def test_other_user_404(self):
        assert requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/contracheque/2026-11", headers=HX).status_code == 404
        assert requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/informe/2026", headers=HX).status_code == 404
        r = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HX)
        assert r.status_code == 200 and all(x["func_id"] != self.func for x in r.json()["vinculos"])

    def test_agenda_salarios(self):
        d = requests.get(f"{BASE_URL}/api/office/agenda-pagamentos?mes=2026-12", headers=HO).json()
        s = next(x for x in d["itens"] if x["tipo"] == "salarios" and "TEST_Empresa" in x["titulo"])
        assert s["data"] == "2026-12-05" and s["status"] == "automatico" and s["valor"] > 0


# ---- Arquivos do WhatsApp: checklist e classificação
class TestWhatsappDocs:
    cid = None
    doc = f"ocd_TEST{uuid.uuid4().hex[:6]}"

    @classmethod
    def setup_class(cls):
        r = requests.post(f"{BASE_URL}/api/office/clients", headers=HO, json={"name": "TEST_Cliente WA", "contact": "11999990000"})
        assert r.status_code in (200, 201), r.text
        cls.cid = r.json().get("client_id") or r.json().get("id")
        DB.office_client_docs.insert_one({"office_id": OID, "client_id": cls.cid, "doc_id": cls.doc, "filename": "TEST_comprovante.jpg", "storage_path": "x",
                                          "content_type": "image/jpeg", "size": 10, "origem": "whatsapp", "kind": "whatsapp",
                                          "created_at": datetime.now(timezone.utc), "deleted_at": None})

    @classmethod
    def teardown_class(cls):
        DB.office_client_docs.delete_one({"doc_id": cls.doc})
        DB.office_clients.delete_one({"office_id": OID, "client_id": cls.cid})

    def test_checklist_has_whatsapp(self):
        r = requests.get(f"{BASE_URL}/api/office/clients/{self.cid}/ficha", headers=HO)
        assert r.status_code == 200, r.text
        txt = json.dumps(r.json(), ensure_ascii=False)
        assert "Recebidos pelo WhatsApp" in txt and self.doc in txt

    def test_classify(self):
        r = requests.put(f"{BASE_URL}/api/office/clients/{self.cid}/docs/{self.doc}/tipo", headers=HO, json={"kind": "nao_existe"})
        assert r.status_code == 422
        r = requests.put(f"{BASE_URL}/api/office/clients/{self.cid}/docs/{self.doc}/tipo", headers=HO, json={"kind": "residencia"})
        assert r.status_code == 200, r.text
        assert DB.office_client_docs.find_one({"doc_id": self.doc})["kind"] == "residencia"
        r = requests.put(f"{BASE_URL}/api/office/clients/{self.cid}/docs/ocd_nope/tipo", headers=HO, json={"kind": "residencia"})
        assert r.status_code == 404
        r = requests.put(f"{BASE_URL}/api/office/clients/{self.cid}/docs/{self.doc}/tipo", headers=HX, json={"kind": "rg_cpf"})
        assert r.status_code in (403, 404)
