# Iter417 Etapa 2: VA (desconto até 20%), PLR (modos/IR/PL-03..05/lançamentos), Ordem de Serviço (empresa + portal funcionário), Editar produto (PD-01)
import os, sys, uuid
from datetime import datetime, timezone
import pytest, requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t
from ui_setup_iter414_empresa_portal import cpf
sys.path.insert(0, '/app/backend')
import folha as fp

A = t.API
DB = t.DB


@pytest.fixture(scope="module")
def env():
    created = {"users": [], "offices": []}
    uid, em, h = t.mk_user("e2o", "empresa"); created["users"].append(uid)
    oid = t.mk_office(h, "TEST_i417 Etapa2", "empresa"); created["offices"].append(oid)
    H = {**h, "X-Office-Id": oid}
    uid2, _, h2 = t.mk_user("e2x", "empresa"); created["users"].append(uid2)
    oid2 = t.mk_office(h2, "TEST_i417 Outro", "empresa"); created["offices"].append(oid2)
    H2 = {**h2, "X-Office-Id": oid2}
    # apoio
    auid, aem, ah = t.mk_user("e2a", "empresa"); created["users"].append(auid)
    inv = requests.post(f"{A}/office/invites", headers=H, json={"email": aem, "role": "apoio"}, timeout=30)
    HA = None
    if inv.status_code == 200 and inv.json().get("invite_token"):
        acc = requests.post(f"{A}/convites/{inv.json()['invite_token']}/aceitar", headers=ah, timeout=30)
        if acc.status_code == 200:
            HA = {**ah, "X-Office-Id": oid}
    eid = t.mk_emp(oid)
    f1 = t.mk_func(oid, eid, "TEST Ana", salario=3000)
    f2 = t.mk_func(oid, eid, "TEST Bia", salario=1000)
    # funcionário com conta no portal (CPF + PIN)
    c = cpf()
    r = requests.post(f"{A}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST Func Portal", "pin": "4171", "email": f"test_i417_{uuid.uuid4().hex[:6]}@exemplo.com", "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    fu = r.json(); created["users"].append(fu["user"]["user_id"])
    HF = {"Authorization": f"Bearer {fu['session_token']}", "Content-Type": "application/json"}
    requests.post(f"{A}/me/perfil-inicial", headers=HF, json={"perfil": "funcionario"}, timeout=30)
    fp_id = t.mk_func(oid, eid, "TEST Func Portal", cpf=f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}")
    yield {"H": H, "H2": H2, "HA": HA, "HF": HF, "oid": oid, "oid2": oid2, "eid": eid, "f1": f1, "f2": f2, "fp": fp_id}
    for o in created["offices"]:
        for col in ("servico_os", "gestao_lanc", "folha_eventos", "folha_funcionarios", "folha_empresas", "folha_competencias", "gestao_estoque", "office_members", "notifications"):
            DB[col].delete_many({"office_id": o})
        DB.pdv_seq.delete_one({"_id": f"os:{o}"})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        DB.offices.delete_one({"office_id": o, "name": {"$regex": "^TEST_"}})
    DB.office_invites.delete_many({"office_id": {"$in": created["offices"]}})
    DB.users.delete_many({"user_id": {"$in": created["users"]}})


FUNC = {"nome": "TEST VA Func", "admissao": "2024-01-01", "salario": 3000, "va": True, "va_modo": "mensal", "va_valor": 600, "va_desconto_pct": 20}


# ---- VA
class TestVA:
    def test_va_create_and_competencia(self, env):
        r = requests.post(f"{A}/folha/empresas/{env['eid']}/funcionarios", headers=env["H"], json=FUNC)
        assert r.status_code == 200, r.text
        fid = r.json()["func_id"]
        assert r.json()["va_valor"] == 600 and r.json()["va_desconto_pct"] == 20
        c = requests.get(f"{A}/folha/empresas/{env['eid']}/competencias/2026-11", headers=env["H"]).json()
        linhas = c["calculo"]["linhas"] if "linhas" in c["calculo"] else c["calculo"].get("funcionarios")
        me = next(x for x in linhas if x.get("func_id") == fid)
        assert me["va_valor"] == 600 and me["va_desconto"] == 120, me
        assert any("Vale-alimentação (20%)" in str(d) for d in me["descontos"]), me["descontos"]
        env["va_fid"] = fid

    def test_va_desconto_acima_20_422(self, env):
        r = requests.post(f"{A}/folha/empresas/{env['eid']}/funcionarios", headers=env["H"], json={**FUNC, "va_desconto_pct": 25})
        assert r.status_code == 422

    def test_va_put_diario(self, env):
        fid = env["va_fid"]
        r = requests.put(f"{A}/folha/empresas/{env['eid']}/funcionarios/{fid}", headers=env["H"], json={**FUNC, "va_modo": "diario", "va_valor": 30, "va_desconto_pct": 10})
        assert r.status_code == 200
        fs = requests.get(f"{A}/folha/empresas/{env['eid']}/funcionarios", headers=env["H"]).json()["funcionarios"]
        me = next(x for x in fs if x["func_id"] == fid)
        assert me["va_modo"] == "diario" and me["va_valor"] == 30
        r = requests.put(f"{A}/folha/empresas/{env['eid']}/funcionarios/{fid}", headers=env["H"], json={**FUNC, "va_modo": "semanal"})
        assert r.status_code == 422
        r = requests.put(f"{A}/folha/empresas/{env['eid']}/funcionarios/{fid}", headers=env["H"], json={**FUNC, "ativo": False})  # sai da PLR/OS
        assert r.status_code == 200


# ---- PLR
class TestPLR:
    def P(self, env, **b):
        return requests.post(f"{A}/folha/empresas/{env['eid']}/plr", headers=env["H"], json=b)

    def test_total_proporcional(self, env):
        r = self.P(env, modo="total", valor=8000, data_pagamento="2026-02-10", func_ids=[env["f1"], env["f2"]])
        assert r.status_code == 200, r.text
        v = {l["nome"]: l["valor"] for l in r.json()["linhas"]}
        assert v == {"TEST Ana": 6000, "TEST Bia": 2000} and r.json()["previa"] is True
        assert r.json()["avisos"], "1º pagamento deve avisar sobre acordo"

    def test_previa_nao_grava(self, env):
        assert DB.folha_eventos.count_documents({"office_id": env["oid"], "tipo": "plr"}) == 0

    def test_pl02_sem_valor(self, env):
        r = self.P(env, modo="percentual", lucro=0, percentual=10, data_pagamento="2026-02-10")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PL-02"

    def test_confirmar_cria_eventos_e_lanc(self, env):
        r = self.P(env, modo="individual", valores={env["f1"]: 12000}, data_pagamento="2026-02-10", confirmar=True)
        assert r.status_code == 200 and r.json()["ok"], r.text
        ln = r.json()["linhas"]
        assert len(ln) == 1 and ln[0]["ir"] == fp.ir_plr(12000) and ln[0]["ir"] > 0
        assert DB.folha_eventos.count_documents({"office_id": env["oid"], "tipo": "plr", "ref": "2026-02-10"}) == 1
        lanc = list(DB.gestao_lanc.find({"office_id": env["oid"], "tipo": "pagar"}, {"_id": 0}))
        assert any(l["categoria"] == "salarios" and abs(l["valor"] - ln[0]["liquido"]) < .01 for l in lanc), lanc
        darf = [l for l in lanc if "3562" in l["descricao"]]
        assert darf and abs(darf[0]["valor"] - ln[0]["ir"]) < .01 and str(darf[0]["vencimento"])[:10] == "2026-03-20", darf

    def test_pl05_mesma_data(self, env):
        r = self.P(env, modo="igual", valor=100, data_pagamento="2026-02-10")
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PL-05"

    def test_pl04_menos_90(self, env):
        r = self.P(env, modo="igual", valor=100, data_pagamento="2026-04-01")
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PL-04"

    def test_segundo_soma_ano_e_pl03(self, env):
        r = self.P(env, modo="individual", valores={env["f1"]: 3000}, data_pagamento="2026-08-10")
        l = r.json()["linhas"][0]
        assert l["recebido_antes"] == 12000 and l["ir"] == round(fp.ir_plr(15000) - fp.ir_plr(12000), 2), l
        assert self.P(env, modo="individual", valores={env["f1"]: 3000}, data_pagamento="2026-08-10", confirmar=True).status_code == 200
        r = self.P(env, modo="igual", valor=100, data_pagamento="2026-12-15")
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PL-03"
        h = requests.get(f"{A}/folha/empresas/{env['eid']}/plr?ano=2026", headers=env["H"]).json()
        assert len(h["pagamentos"]) == 2 and h["restantes"] == 0 and h["pagamentos"][0]["valor"] == 12000

    def test_plr_isolamento_e_apoio(self, env):
        r = requests.post(f"{A}/folha/empresas/{env['eid']}/plr", headers=env["H2"], json={"modo": "igual", "valor": 1, "data_pagamento": "2027-01-10"})
        assert r.status_code in (403, 404)
        if env["HA"]:
            r = requests.post(f"{A}/folha/empresas/{env['eid']}/plr", headers=env["HA"], json={"modo": "igual", "valor": 1, "data_pagamento": "2027-01-10"})
            assert r.status_code == 403


# ---- OS
class TestOS:
    def test_criar_e_validacoes(self, env):
        H = env["H"]
        r = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Cliente", "descricao": "Instalar ar", "valor": 450, "func_id": env["fp"]})
        assert r.status_code == 200 and r.json()["status"] == "aberta" and r.json()["func_nome"] == "TEST Func Portal", r.text
        env["os1"] = r.json()["os_id"]
        r = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST C2", "descricao": "Pintar", "valor": 100, "func_id": "nao_existe"})
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "OS-01"
        r = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST C2", "descricao": "Pintar", "valor": 100, "func_id": env["va_fid"]})  # inativo
        assert r.status_code == 404
        r = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST C3", "descricao": "Limpar", "valor": 80, "func_id": env["f2"]})
        env["os2"] = r.json()["os_id"]
        lst = requests.get(f"{A}/office/os", headers=H).json()
        assert len(lst["os"]) == 2 and lst["os"][0]["numero"] > lst["os"][1]["numero"]
        assert env["va_fid"] not in [f["func_id"] for f in lst["funcionarios"]]
        assert len(requests.get(f"{A}/office/os?status=aberta", headers=H).json()["os"]) == 2

    def test_trocar_e_bloqueios(self, env):
        H = env["H"]
        r = requests.patch(f"{A}/office/os/{env['os2']}", headers=H, json={"acao": "trocar", "func_id": env["f1"]})
        assert r.status_code == 200 and r.json()["func_nome"] == "TEST Ana"
        assert requests.patch(f"{A}/office/os/{env['os2']}", headers=H, json={"acao": "liberar"}).json()["detail"]["codigo"] == "OS-02"
        assert requests.patch(f"{A}/office/os/{env['os2']}", headers=H, json={"acao": "devolver"}).json()["detail"]["codigo"] == "OS-03"
        r = requests.patch(f"{A}/office/os/{env['os2']}", headers=H, json={"acao": "cancelar"})
        assert r.status_code == 200 and r.json()["status"] == "cancelada"

    def test_portal_lista_sem_valor_e_ok(self, env):
        HF = env["HF"]
        r = requests.get(f"{A}/portal-funcionario/{env['fp']}/os", headers=HF)
        assert r.status_code == 200, r.text
        os_ = r.json()["os"]
        assert len(os_) == 1 and "valor" not in os_[0] and "client_id" not in os_[0]
        # não pode dar ok na OS de outro funcionário / de outro fid
        assert requests.post(f"{A}/portal-funcionario/{env['fp']}/os/{env['os2']}/ok", headers=HF, json={}).status_code == 409
        assert requests.get(f"{A}/portal-funcionario/{env['f1']}/os", headers=HF).status_code in (403, 404)
        r = requests.post(f"{A}/portal-funcionario/{env['fp']}/os/{env['os1']}/ok", headers=HF, json={"obs": "feito"})
        assert r.status_code == 200 and r.json()["ok"]
        r = requests.post(f"{A}/portal-funcionario/{env['fp']}/os/{env['os1']}/ok", headers=HF, json={})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-06"
        assert requests.get(f"{A}/office/os", headers=HF).status_code in (400, 403, 404)

    def test_relatorio(self, env):
        rel = requests.get(f"{A}/office/os/relatorio", headers=env["H"]).json()
        assert rel["aguardando_conferencia"] == 1 and rel["aguardando_funcionario"] == 0
        assert rel["ranking"][0]["nome"] == "TEST Func Portal" and rel["ranking"][0]["servicos"] == 1 and rel["ranking"][0]["valor"] == 450
        assert requests.get(f"{A}/office/os/relatorio?mes=2026-1", headers=env["H"]).status_code == 422

    def test_devolver_e_liberar(self, env):
        H = env["H"]
        r = requests.patch(f"{A}/office/os/{env['os1']}", headers=H, json={"acao": "devolver", "obs": "faltou foto"})
        assert r.status_code == 200 and r.json()["status"] == "aberta"
        assert requests.post(f"{A}/portal-funcionario/{env['fp']}/os/{env['os1']}/ok", headers=env["HF"], json={}).status_code == 200
        r = requests.patch(f"{A}/office/os/{env['os1']}", headers=H, json={"acao": "liberar"})
        assert r.status_code == 200 and r.json()["status"] == "liberada" and r.json()["lanc_id"]
        l = DB.gestao_lanc.find_one({"lanc_id": r.json()["lanc_id"]}, {"_id": 0})
        assert l["tipo"] == "receber" and l["categoria"] == "servicos" and l["valor"] == 450
        r = requests.patch(f"{A}/office/os/{env['os1']}", headers=H, json={"acao": "cancelar"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "OS-05"
        assert requests.patch(f"{A}/office/os/{env['os1']}", headers=H, json={"acao": "trocar", "func_id": env["f1"]}).status_code == 409

    def test_os_isolamento_e_apoio(self, env):
        assert requests.patch(f"{A}/office/os/{env['os1']}", headers=env["H2"], json={"acao": "cancelar"}).status_code == 404
        assert requests.get(f"{A}/office/os", headers=env["H2"]).json()["os"] == []
        assert requests.post(f"{A}/office/os", headers=env["H2"], json={"cliente": "TEST X", "descricao": "xx", "valor": 1, "func_id": env["f1"]}).status_code == 404
        if not env["HA"]:
            pytest.skip("apoio não criado")
        assert requests.get(f"{A}/office/os", headers=env["HA"]).status_code == 403
        assert requests.get(f"{A}/office/os/relatorio", headers=env["HA"]).status_code == 403


# ---- Editar produto
class TestEditarProduto:
    def test_editar_e_pd01(self, env):
        H = env["H"]
        a = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Prod A", "preco": 10, "codigo_barras": "7891000100103"})
        b = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Prod B", "preco": 5, "codigo_barras": "7891000100110"})
        assert a.status_code == 200 and b.status_code == 200, a.text + b.text
        ia, ib = a.json()["item_id"], b.json()["item_id"]
        r = requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=H, json={"preco": 12.5, "custo": 7, "sku": "SKU-1", "categoria": "Bebidas", "codigo_barras": "7891000100127", "nome": "TEST Prod A2", "minimo": 3, "unidade": "cx"})
        assert r.status_code == 200, r.text
        it = next(x for x in requests.get(f"{A}/office/gestao/estoque", headers=H).json()["itens"] if x["item_id"] == ia)
        assert (it["preco"], it["custo"], it["sku"], it["categoria"], it["codigo_barras"], it["nome"], it["minimo"], it["unidade"]) == (12.5, 7, "SKU-1", "Bebidas", "7891000100127", "TEST Prod A2", 3, "cx")
        r = requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=H, json={"codigo_barras": "7891000100110"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PD-01"
        assert requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=H, json={"codigo_barras": "7891000100127"}).status_code == 200  # o próprio
        assert requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=H, json={"preco": -1}).status_code == 422
        assert requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=env["H2"], json={"preco": 1}).status_code == 404
        if env["HA"]:
            assert requests.patch(f"{A}/office/gestao/estoque/{ia}", headers=env["HA"], json={"preco": 1}).status_code == 403


# ---- Concorrência (duplo toque): deve criar só 1 lançamento. FALHA até o main agent tornar liberar/confirmar atômicos.
class TestConcorrencia:
    def _par(self, fn, n=8):
        import threading
        out = []
        th = [threading.Thread(target=lambda: out.append(fn())) for _ in range(n)]
        [x.start() for x in th]; [x.join() for x in th]
        return out

    def test_os_liberar_duplo(self, env):
        H = env["H"]
        o = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Race", "descricao": "Race", "valor": 99, "func_id": env["f1"]}).json()
        DB.servico_os.update_one({"os_id": o["os_id"]}, {"$set": {"status": "realizada", "realizada_em": datetime.now(timezone.utc)}})
        self._par(lambda: requests.patch(f"{A}/office/os/{o['os_id']}", headers=H, json={"acao": "liberar"}).status_code)
        assert DB.gestao_lanc.count_documents({"office_id": env["oid"], "descricao": {"$regex": f"^OS nº {o['numero']} "}}) == 1

    def test_plr_confirmar_duplo(self, env):
        H = env["H"]
        self._par(lambda: requests.post(f"{A}/folha/empresas/{env['eid']}/plr", headers=H, json={"modo": "igual", "valor": 10, "data_pagamento": "2027-06-10", "confirmar": True}).status_code)
        assert DB.gestao_lanc.count_documents({"office_id": env["oid"], "descricao": {"$regex": "^PLR 10/06/2027"}}) == 1
