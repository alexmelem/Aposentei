"""Iter399: conferência extrato x NF, nota de fornecedor, painel de vendas, portal do funcionário endurecido.
Requer: python tests/ui_setup_iter336_apoio.py setup  (tokens em /tmp/iter336.json)."""
import json, os, uuid, random
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CFG = json.load(open('/tmp/iter336.json'))
OWNER, APOIO, OUTRO = CFG['owner'], CFG['apoio'], CFG['outro']
OID = OWNER['office_id']
MES = "2026-10"
U = uuid.uuid4().hex[:6]


def H(tok, json_ct=True):
    h = {"Authorization": f"Bearer {tok}"}
    if json_ct:
        h["Content-Type"] = "application/json"
    return h


HO, HA, HX = H(OWNER['token']), H(APOIO['token']), H(OUTRO['token'])


def dt(d):
    return datetime.fromisoformat(d + "T15:00:00").replace(tzinfo=timezone.utc)


# ---- Conferência extrato x nota fiscal
class TestConferencia:
    nf1, nf2, nf3, a1, a2, a3 = (f"nf_TEST{U}1", f"nf_TEST{U}2", f"nf_TEST{U}3", f"pay_TEST{U}1", f"pay_TEST{U}2", f"pay_TEST{U}3")
    pg1, pg2 = f"TEST_pg{U}1", f"TEST_pg{U}2"

    @classmethod
    def setup_class(cls):
        DB.nfse_notas.insert_many([
            {"office_id": OID, "nf_id": cls.nf1, "referencia": "TEST_ref_" + cls.nf1, "status": "autorizada", "competencia": MES, "valor": 500.0, "tomador_nome": "TEST_Joao Silva", "descricao": "TEST_Consultoria", "numero": "101", "client_id": "oc_TEST1"},
            {"office_id": OID, "nf_id": cls.nf2, "referencia": "TEST_ref_" + cls.nf2, "status": "autorizada", "competencia": MES, "valor": 999.0, "tomador_nome": "Zeca Nada", "descricao": "TEST_Parecer", "numero": "102"},
            {"office_id": OID, "nf_id": cls.nf3, "referencia": "TEST_ref_" + cls.nf3, "status": "autorizada", "competencia": MES, "valor": 77.0, "tomador_nome": "Ninguem", "descricao": "TEST_Avulso", "numero": "103"}])
        DB.baas_transacoes.insert_many([
            {"office_id": OID, "asaas_id": cls.a1, "tipo": "COBRANCA", "status": "RECEIVED", "valor": 500.0, "contraparte": "Fulano", "client_id": "oc_TEST1", "pago_em": dt(MES + "-12"), "em": dt(MES + "-01"), "descricao": "TEST_c1"},
            {"office_id": OID, "asaas_id": cls.a2, "tipo": "COBRANCA", "status": "RECEIVED", "valor": 250.0, "contraparte": "Beltrano", "pago_em": dt(MES + "-15"), "em": dt(MES + "-02"), "descricao": "TEST_c2"},
            {"office_id": OID, "asaas_id": cls.a3, "tipo": "COBRANCA", "status": "PENDING", "valor": 80.0, "contraparte": "Ciclano", "em": dt(MES + "-03"), "descricao": "TEST_c3"}])
        DB.forn_pagamentos.insert_many([
            {"office_id": OID, "pag_id": cls.pg1, "forn_id": "fn_TEST", "fornecedor": "TEST_Forn A", "descricao": "Aluguel", "valor": 1000.0, "vencimento": MES + "-10", "status": "pago", "pago_em": MES + "-10", "avisado": True},
            {"office_id": OID, "pag_id": cls.pg2, "forn_id": "fn_TEST", "fornecedor": "TEST_Forn B", "descricao": "Luz", "valor": 200.0, "vencimento": MES + "-11", "status": "pago", "pago_em": MES + "-11", "avisado": True,
             "nota": {"numero": "NF-9", "em": dt(MES + "-11")}}])

    @classmethod
    def teardown_class(cls):
        DB.nfse_notas.delete_many({"nf_id": {"$in": [cls.nf1, cls.nf2, cls.nf3]}})
        DB.baas_transacoes.delete_many({"asaas_id": {"$in": [cls.a1, cls.a2, cls.a3]}})
        DB.forn_pagamentos.delete_many({"pag_id": {"$in": [cls.pg1, cls.pg2]}})

    def test_01_shape_and_matching(self):
        r = requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}", headers=HO)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("entradas", "notas_sem_entrada", "fornecedores", "salarios", "guias", "tarifas", "pendencias", "resumo"):
            assert k in d
        com = {x["asaas_id"]: x for x in d["entradas"]["com_nota"]}
        assert com[self.a1]["nota"]["nf_id"] == self.nf1
        assert any(x["asaas_id"] == self.a2 for x in d["entradas"]["sem_nota"])
        assert all(x["asaas_id"] != self.a3 for x in d["entradas"]["sem_nota"] + d["entradas"]["com_nota"])  # PENDING não entra
        ns = {x["nf_id"] for x in d["notas_sem_entrada"]}
        assert self.nf2 in ns and self.nf3 in ns and self.nf1 not in ns
        assert any(x["pag_id"] == self.pg2 and x["nota"] == "NF-9" for x in d["fornecedores"]["com_nota"])
        assert any(x["pag_id"] == self.pg1 for x in d["fornecedores"]["sem_nota"])
        assert d["pendencias"] >= 4 and d["resumo"]["recebido_com_nota"] >= 500

    def test_02_vincular_manual_and_undo(self):
        r = requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HO, json={"asaas_id": self.a2, "nf_id": self.nf2})
        assert r.status_code == 200, r.text
        d = requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}", headers=HO).json()
        assert any(x["asaas_id"] == self.a2 and x["nota"]["nf_id"] == self.nf2 for x in d["entradas"]["com_nota"])
        assert self.nf2 not in {x["nf_id"] for x in d["notas_sem_entrada"]}
        r = requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HO, json={"asaas_id": self.a2, "nf_id": None})
        assert r.status_code == 200
        d = requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}", headers=HO).json()
        assert any(x["asaas_id"] == self.a2 for x in d["entradas"]["sem_nota"])

    def test_03_vincular_errors(self):
        r = requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HO, json={"asaas_id": self.a2, "nf_id": "nf_nao_existe"})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CF-01"
        r = requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HO, json={"asaas_id": "pay_nao_existe", "nf_id": self.nf2})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CF-02"
        # outro escritório não liga nota deste
        r = requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HX, json={"asaas_id": self.a2, "nf_id": self.nf2})
        assert r.status_code == 404

    def test_04_pdf(self):
        r = requests.get(f"{BASE_URL}/api/office/conferencia-nf/pdf?mes={MES}", headers=HO)
        assert r.status_code == 200 and r.content[:4] == b"%PDF" and len(r.content) > 1500

    def test_05_apoio_and_validation(self):
        assert requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}", headers=HA).status_code == 403
        assert requests.get(f"{BASE_URL}/api/office/conferencia-nf/pdf?mes={MES}", headers=HA).status_code == 403
        assert requests.post(f"{BASE_URL}/api/office/conferencia-nf/vincular", headers=HA, json={"asaas_id": self.a2, "nf_id": None}).status_code == 403
        assert requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes=2026-1", headers=HO).status_code == 422
        assert requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}").status_code in (401, 403)

    def test_06_other_office_isolated(self):
        d = requests.get(f"{BASE_URL}/api/office/conferencia-nf?mes={MES}", headers=HX).json()
        assert all(x["asaas_id"] not in (self.a1, self.a2) for x in d["entradas"]["com_nota"] + d["entradas"]["sem_nota"])


# ---- Nota do fornecedor no pagamento
class TestFornNota:
    pg = f"TEST_pgn{U}"

    @classmethod
    def setup_class(cls):
        DB.forn_pagamentos.insert_one({"office_id": OID, "pag_id": cls.pg, "forn_id": "fn_TEST", "fornecedor": "TEST_Forn N", "descricao": "Serviço", "valor": 300.0,
                                       "vencimento": "2026-12-05", "status": "pago", "pago_em": "2026-12-05", "avisado": True})

    @classmethod
    def teardown_class(cls):
        DB.forn_pagamentos.delete_one({"pag_id": cls.pg})

    def test_01_numero_only(self):
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(OWNER['token'], False), data={"numero": "123"})
        assert r.status_code == 200 and r.json() == {"ok": True, "numero": "123", "arquivo": False}, r.text
        assert requests.get(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=HO).status_code == 404
        pagos = requests.get(f"{BASE_URL}/api/office/fornecedores", headers=HO).json()["pagos"]
        assert any(p["pag_id"] == self.pg and p["nota"] == "123" for p in pagos)

    def test_02_pdf_upload_and_get(self):
        pdf = b"%PDF-1.4\n%TEST nota\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(OWNER['token'], False),
                          data={"numero": "456"}, files={"file": ("nota.pdf", pdf, "application/pdf")})
        assert r.status_code == 200 and r.json()["arquivo"] is True, r.text
        g = requests.get(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=HO)
        assert g.status_code == 200 and g.content == pdf and g.headers["content-type"].startswith("application/pdf")

    def test_03_bad_file_and_missing(self):
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(OWNER['token'], False),
                          data={"numero": "789"}, files={"file": ("x.exe", b"MZ\x90\x00garbage", "application/octet-stream")})
        assert r.status_code == 415 and r.json()["detail"]["codigo"] == "FN-07"
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(OWNER['token'], False), data={})
        assert r.status_code == 422
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/pg_nope/nota", headers=H(OWNER['token'], False), data={"numero": "1"})
        assert r.status_code == 404
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(APOIO['token'], False), data={"numero": "1"})
        assert r.status_code == 403
        r = requests.post(f"{BASE_URL}/api/office/fornecedores/pagamentos/{self.pg}/nota", headers=H(OUTRO['token'], False), data={"numero": "1"})
        assert r.status_code == 404
        # nota anterior preservada após o 415
        assert DB.forn_pagamentos.find_one({"pag_id": self.pg})["nota"]["numero"] == "456"


# ---- Painel de vendas e notas
class TestPainel:
    nf, acbr, a1, lc = f"nf_TESTp{U}", f"TESTp{U}", f"pay_TESTp{U}", f"lc_TESTp{U}"

    @classmethod
    def setup_class(cls):
        DB.nfse_notas.insert_one({"office_id": OID, "nf_id": cls.nf, "referencia": "TEST_ref_" + cls.nf, "status": "autorizada", "competencia": "2025-03", "valor": 400.0, "tomador_nome": "TEST_Maria", "descricao": "TEST_Planejamento", "numero": "7", "client_id": "oc_TP"})
        DB.acbr_docs.insert_one({"office_id": OID, "id": cls.acbr, "tipo": "nfe", "em": dt("2025-05-10"), "numero": "55",
                                 "form": {"produtos": [{"descricao": "TEST_Caneta", "quantidade": 10, "valor_unitario": 2.5}]}})
        DB.baas_transacoes.insert_one({"office_id": OID, "asaas_id": cls.a1, "tipo": "COBRANCA", "status": "RECEIVED", "valor": 400.0, "contraparte": "X", "client_id": "oc_TP",
                                       "em": dt("2025-03-05"), "pago_em": dt("2025-03-10"), "descricao": "TEST_venda"})
        DB.gestao_lanc.insert_one({"office_id": OID, "lanc_id": cls.lc, "tipo": "receber", "descricao": "TEST_lanc", "valor": 60.0, "vencimento": "2025-06-10", "removido_em": None, "cobranca": None})

    @classmethod
    def teardown_class(cls):
        DB.nfse_notas.delete_one({"nf_id": cls.nf})
        DB.acbr_docs.delete_one({"id": cls.acbr})
        DB.baas_transacoes.delete_one({"asaas_id": cls.a1})
        DB.gestao_lanc.delete_one({"lanc_id": cls.lc})

    def test_01_painel(self):
        r = requests.get(f"{BASE_URL}/api/office/painel-vendas?ano=2025", headers=HO)
        assert r.status_code == 200, r.text
        d = r.json()
        assert len(d["meses"]) == 12 and d["meses"][2]["servico_qtd"] >= 1 and d["meses"][4]["produto_valor"] >= 25
        assert d["totais"]["servico_valor"] >= 400 and d["totais"]["produto_qtd"] >= 1
        assert any(s["nome"] == "TEST_Planejamento" for s in d["servicos_top"])
        assert any(p["nome"] == "TEST_Caneta" and p["qtd"] == 10 for p in d["produtos_top"])
        v = next(x for x in d["vendas"] if x["id"] == self.a1)
        assert v["etapas"] == {"vendido": True, "nota": True, "cobrado": True, "recebido": True} and v["nota"] == "NFS-e 7"
        l = next(x for x in d["vendas"] if x["id"] == self.lc)
        assert l["etapas"]["cobrado"] is False and l["etapas"]["recebido"] is False and l["vencido"] is True
        assert set(d["funil"]) == {"vendido", "nota", "cobrado", "recebido"} and d["funil"]["vendido"] >= 2

    def test_02_access(self):
        assert requests.get(f"{BASE_URL}/api/office/painel-vendas?ano=2025", headers=HA).status_code == 403
        assert requests.get(f"{BASE_URL}/api/office/painel-vendas?ano=1999", headers=HO).status_code == 422
        d = requests.get(f"{BASE_URL}/api/office/painel-vendas?ano=2025", headers=HX).json()
        assert all(x["id"] != self.a1 for x in d["vendas"])


# ---- Portal do funcionário: confere cadastro, senão pede à empresa
def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        d = (sum(v * (len(n) + 1 - i) for i, v in enumerate(n)) * 10) % 11
        n.append(d if d < 10 else 0)
    return "".join(map(str, n))


class TestPortalSeguro:
    cpf = _cpf()
    emp, func = f"TEST_empS{U}", f"TEST_fS{U}"

    @classmethod
    def setup_class(cls):
        c = cls.cpf  # cpf único em users: a 2ª conta usa o mesmo CPF formatado
        DB.users.update_one({"user_id": APOIO["user_id"]}, {"$set": {"cpf": c}})
        DB.users.update_one({"user_id": OUTRO["user_id"]}, {"$set": {"cpf": f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"}})
        DB.folha_empresas.insert_one({"office_id": OID, "empresa_id": cls.emp, "razao": "TEST_EmpS", "regime": "simples"})
        DB.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": cls.emp, "func_id": cls.func, "nome": "TEST_Bruna Costa", "email": "outra@exemplo.com", "cpf": cls.cpf, "admissao": "2024-02-01", "salario": 3000, "ativo": True})

    @classmethod
    def teardown_class(cls):
        for u in (APOIO, OUTRO):
            DB.users.update_one({"user_id": u["user_id"]}, {"$unset": {"cpf": ""}})
        for c in ("folha_empresas", "folha_funcionarios", "portal_pedidos"):
            DB[c].delete_many({"office_id": OID, "empresa_id": cls.emp})

    def test_01_mismatch_creates_pedido(self):
        r = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HA)
        assert r.status_code == 200, r.text
        d = r.json()
        assert all(v["func_id"] != self.func for v in d["vinculos"]) and d["aguardando"] >= 1
        requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HA)  # repetir não duplica
        assert DB.portal_pedidos.count_documents({"func_id": self.func, "user_id": APOIO["user_id"]}) == 1
        assert requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/informe/2026", headers=HA).status_code == 404

    def test_02_office_lists_and_apoio_cannot(self):
        r = requests.get(f"{BASE_URL}/api/folha/portal-pedidos", headers=HO)
        assert r.status_code == 200, r.text
        p = next(x for x in r.json() if x["func_id"] == self.func)
        assert p["conta_email"] == APOIO["email"] and p["status"] == "pendente" and "user_id" not in p
        TestPortalSeguro.pid = p["pedido_id"]
        assert requests.get(f"{BASE_URL}/api/folha/portal-pedidos", headers=HA).status_code == 403
        assert requests.post(f"{BASE_URL}/api/folha/portal-pedidos/{p['pedido_id']}", headers=HA, json={"aprovar": True}).status_code == 403
        assert requests.post(f"{BASE_URL}/api/folha/portal-pedidos/{p['pedido_id']}", headers=HX, json={"aprovar": True}).status_code == 404

    def test_03_approve_links(self):
        r = requests.post(f"{BASE_URL}/api/folha/portal-pedidos/{self.pid}", headers=HO, json={"aprovar": True})
        assert r.status_code == 200, r.text
        assert DB.folha_funcionarios.find_one({"func_id": self.func})["portal_user_id"] == APOIO["user_id"]
        d = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HA).json()
        assert any(v["func_id"] == self.func for v in d["vinculos"])
        assert requests.post(f"{BASE_URL}/api/folha/portal-pedidos/{self.pid}", headers=HO, json={"aprovar": True}).status_code == 404

    def test_04_second_account_same_cpf_gets_nothing(self):
        d = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HX).json()
        assert all(v["func_id"] != self.func for v in d["vinculos"])
        assert requests.get(f"{BASE_URL}/api/portal-funcionario/{self.func}/informe/2026", headers=HX).status_code == 404
        # vínculo do primeiro continua
        assert DB.folha_funcionarios.find_one({"func_id": self.func})["portal_user_id"] == APOIO["user_id"]

    def test_05_name_match_autolinks(self):
        f2 = f"TEST_fN{U}"
        DB.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": self.emp, "func_id": f2, "nome": "Test I336 da Silva Outro", "cpf": self.cpf, "ativo": True, "admissao": "2024-01-01", "salario": 2000})
        d = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HX).json()
        assert any(v["func_id"] == f2 for v in d["vinculos"]), d
