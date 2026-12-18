# Iter382: extrato bancário e Fiscal (NFS-e) escopados pela empresa ativa no perfil Empresa; aviso de créditos 20% (escritório TEST_ isolado, sem e-mail real).
# Requer: python tests/ui_setup_iter375.py setup (tokens em /tmp/iter375.json). Limpa só o que cria.
import asyncio
import json
import os
import random
import uuid
from datetime import date, datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def H(tok, js=True):
    h = {"Authorization": f"Bearer {tok}"}
    if js:
        h["Content-Type"] = "application/json"
    return h


def cnpj_gen():
    b = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        s = sum(x * p for x, p in zip(b, pesos)) % 11
        b.append(0 if s < 2 else 11 - s)
    return "".join(map(str, b))


@pytest.fixture(scope="module")
def emp():
    try:
        d = json.load(open("/tmp/iter375.json"))
    except Exception:
        pytest.skip("rode ui_setup_iter375.py setup")
    e, c = d["empresa"], d["contabil"]
    t = e["token"]
    cnpj_f = cnpj_gen()
    r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Filial382", "cnpj": cnpj_f, "tipo": "filial"}, timeout=30)
    assert r.status_code == 200, r.text
    fil = [x for x in r.json()["empresas"] if x["nome"] == "TEST_Filial382"][0]["eid"]
    st = {"e": e, "c": c, "fil": fil, "cnpj_f": cnpj_f, "lancs": [], "emit_ids": [], "nota_ids": []}
    yield st
    oid = e["office_id"]
    db.gestao_lanc.delete_many({"office_id": oid, "lanc_id": {"$in": st["lancs"]}})
    db.gestao_lanc.delete_many({"office_id": oid, "origem": "extrato", "descricao": {"$regex": "^TEST_"}})
    db.gestao_extrato.delete_many({"office_id": oid})
    db.nfse_emitentes.delete_many({"emit_id": {"$in": st["emit_ids"]}})
    db.nfse_notas.delete_many({"nota_id": {"$in": st["nota_ids"]}})
    db.office_empresas.delete_many({"office_id": oid, "eid": fil})
    db.office_prefs.delete_many({"office_id": oid, "user_id": e["user_id"]})


def _ativa(t, eid):
    r = requests.put(f"{API}/office/empresas/ativa", headers=H(t), json={"eid": eid}, timeout=30)
    assert r.status_code == 200 and r.json()["ativa"] == eid, r.text


def _lanc(st, desc, valor):
    r = requests.post(f"{API}/office/gestao/lancamentos", headers=H(st["e"]["token"]), json={"tipo": "receber", "descricao": desc, "valor": valor, "vencimento": date.today().isoformat(), "pago": False}, timeout=30)
    assert r.status_code == 200, r.text
    st["lancs"].append(r.json()["lanc_id"])
    return r.json()["lanc_id"]


def _upload(t, csv_txt):
    return requests.post(f"{API}/office/gestao/extrato", headers=H(t, js=False), files={"file": ("extrato.csv", csv_txt.encode(), "text/csv")}, timeout=60)


# Conciliação bancária por empresa ativa
class TestExtratoEmpresa:
    def test_extrato_filial_nao_baixa_sede(self, emp):
        st, t = emp, emp["e"]["token"]
        v = round(random.uniform(100, 900), 2)
        v2 = round(v + 0.37, 2)
        _ativa(t, "principal")
        sede = _lanc(st, "TEST_sede382", v)
        _ativa(t, st["fil"])
        fil = _lanc(st, "TEST_fil382", v2)
        hoje = date.today().strftime("%d/%m/%Y")
        csv_txt = f"data;descricao;valor\n{hoje};TEST_mov_a;{v:.2f}\n{hoje};TEST_mov_b;{v2:.2f}\n".replace(".", ",", 0)
        r = _upload(t, csv_txt)
        assert r.status_code == 200, r.text
        o = r.json()
        st["csv"], st["v"], st["sede"], st["fil_l"] = csv_txt, v, sede, fil
        assert o["lidos"] == 2 and o["repetidos"] == 0
        assert [x["lanc_id"] for x in o["conciliados"]] == [fil], o
        assert len(o["sem_par"]) == 1 and abs(o["sem_par"][0]["valor"] - v) < 0.01
        st["chave_fil"] = o["sem_par"][0]["chave"]
        assert db.gestao_lanc.find_one({"lanc_id": sede})["pago_em"] is None  # sede não baixada
        assert db.gestao_lanc.find_one({"lanc_id": fil})["pago_em"] is not None

    def test_pendentes_so_da_ativa(self, emp):
        st, t = emp, emp["e"]["token"]
        _ativa(t, st["fil"])
        r = requests.get(f"{API}/office/gestao/extrato", headers=H(t), timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert j["empresa"] == "TEST_Filial382"
        assert st["chave_fil"] in {p["chave"] for p in j["pendentes"]}
        _ativa(t, "principal")
        j = requests.get(f"{API}/office/gestao/extrato", headers=H(t), timeout=30).json()
        assert j["empresa"] and j["empresa"] != "TEST_Filial382"
        assert st["chave_fil"] not in {p["chave"] for p in j["pendentes"]}

    def test_resolver_outra_empresa_404(self, emp):
        st, t = emp, emp["e"]["token"]
        _ativa(t, "principal")
        r = requests.post(f"{API}/office/gestao/extrato/resolver", headers=H(t), json={"chave": st["chave_fil"], "lanc_id": st["sede"]}, timeout=30)
        assert r.status_code == 404, r.text
        assert db.gestao_lanc.find_one({"lanc_id": st["sede"]})["pago_em"] is None

    def test_mesmo_arquivo_na_sede_nao_repetido(self, emp):
        st, t = emp, emp["e"]["token"]
        _ativa(t, "principal")
        o = _upload(t, st["csv"]).json()
        assert o["repetidos"] == 0, o
        assert st["sede"] in [x["lanc_id"] for x in o["conciliados"]]
        assert db.gestao_lanc.find_one({"lanc_id": st["sede"]})["pago_em"] is not None
        o2 = _upload(t, st["csv"]).json()  # reimportar na sede: repetido
        assert o2["repetidos"] == 2
        _ativa(t, st["fil"])
        assert _upload(t, st["csv"]).json()["repetidos"] == 2

    def test_resolver_na_filial_lanca_na_filial(self, emp):
        st, t = emp, emp["e"]["token"]
        _ativa(t, st["fil"])
        r = requests.post(f"{API}/office/gestao/extrato/resolver", headers=H(t), json={"chave": st["chave_fil"]}, timeout=30)
        assert r.status_code == 200, r.text
        lid = r.json()["lanc_id"]
        st["lancs"].append(lid)
        assert db.gestao_lanc.find_one({"lanc_id": lid})["eid"] == st["fil"]


# Fiscal (NFS-e) pela empresa ativa
class TestFiscalEmpresa:
    def _seed(self, st):
        oid = st["e"]["office_id"]
        if st["emit_ids"]:
            return
        outro = cnpj_gen()
        st["cnpj_sede"] = outro
        for cn, nome in ((st["cnpj_f"], "TEST_emit_fil"), (outro, "TEST_emit_sede")):
            eid = f"em_TEST{uuid.uuid4().hex[:8]}"
            db.nfse_emitentes.insert_one({"office_id": oid, "cnpj": cn, "nome": nome, "emit_id": eid, "removido_em": None, "certificado_ok": True, "config_ok": True, "regime": "simples", "criado_em": datetime.now(timezone.utc)})
            st["emit_ids"].append(eid)
            nid = f"nf_TEST{uuid.uuid4().hex[:8]}"
            db.nfse_notas.insert_one({"office_id": oid, "nota_id": nid, "cnpj": cn, "status": "autorizada", "referencia": f"TEST_{nid}", "valor": 10.0, "tomador_nome": nome, "criado_em": datetime.now(timezone.utc)})
            st["nota_ids"].append(nid)

    def test_estado_filial(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, st["fil"])
        r = requests.get(f"{API}/office/nfse/estado", headers=H(t), timeout=30)
        if r.status_code == 503:
            pytest.skip("ACBr desligada")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["empresa_ativa"]["eid"] == st["fil"] and j["empresa_ativa"]["cnpj"] == st["cnpj_f"] and j["empresa_ativa"]["nome"] == "TEST_Filial382"
        assert {e["cnpj"] for e in j["emitentes"]} == {st["cnpj_f"]}

    def test_estado_sede_sem_cnpj_exclui_filial(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, "principal")
        j = requests.get(f"{API}/office/nfse/estado", headers=H(t), timeout=30).json()
        assert j["empresa_ativa"]["eid"] == "principal"
        assert {e["cnpj"] for e in j["emitentes"]} == {st["cnpj_sede"]}

    def test_notas_filtradas(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, st["fil"])
        r = requests.get(f"{API}/office/nfse/notas", headers=H(t), timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        rows = j.get("notas", j) if isinstance(j, dict) else j
        assert {n["cnpj"] for n in rows} == {st["cnpj_f"]}, rows
        _ativa(t, "principal")
        j = requests.get(f"{API}/office/nfse/notas", headers=H(t), timeout=60).json()
        rows = j.get("notas", j) if isinstance(j, dict) else j
        assert st["cnpj_f"] not in {n["cnpj"] for n in rows}
        assert st["cnpj_sede"] in {n["cnpj"] for n in rows}

    def test_acbr_status_filtrado(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, st["fil"])
        r = requests.get(f"{API}/office/acbr/status", headers=H(t), timeout=60)
        assert r.status_code == 200, r.text
        txt = json.dumps(r.json())
        assert st["cnpj_f"] in txt and st["cnpj_sede"] not in txt

    def test_emitente_cnpj_outro_422_nf17(self, emp):
        st, t = emp, emp["e"]["token"]
        _ativa(t, st["fil"])
        body = {"cnpj": cnpj_gen(), "nome_razao_social": "TEST_x", "email": "x@exemplo.com", "logradouro": "Rua A", "numero": "1", "bairro": "Centro",
                "codigo_municipio": "3550308", "uf": "SP", "cep": "01001000"}
        r = requests.post(f"{API}/office/nfse/emitentes", headers=H(t), json=body, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-17", r.text
        _ativa(t, "principal")  # sede sem CNPJ: CNPJ da filial também é recusado
        r = requests.post(f"{API}/office/nfse/emitentes", headers=H(t), json={**body, "cnpj": st["cnpj_f"]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "NF-17", r.text

    def test_emitir_cnpj_outra_empresa_409_nf16(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, "principal")
        body = {"cnpj": st["cnpj_f"], "tomador_doc": "52998224725", "tomador_nome": "TEST_tom", "valor": 10, "descricao": "TEST_servico", "codigo_servico": "010101"}
        r = requests.post(f"{API}/office/nfse/notas", headers=H(t), json=body, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-16", r.text

    def test_emitir_cnpj_sede_com_filial_ativa_409_nf16(self, emp):
        st, t = emp, emp["e"]["token"]
        self._seed(st)
        _ativa(t, st["fil"])
        body = {"cnpj": st["cnpj_sede"], "tomador_doc": "52998224725", "tomador_nome": "TEST_tom", "valor": 10, "descricao": "TEST_servico", "codigo_servico": "010101"}
        r = requests.post(f"{API}/office/nfse/notas", headers=H(t), json=body, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "NF-16", r.text

    def test_contabil_sem_empresa_ativa(self, emp):
        r = requests.get(f"{API}/office/nfse/estado", headers=H(emp["c"]["token"]), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["empresa_ativa"] is None


# Aviso de créditos 20% (lógica, escritório TEST_ isolado; send_email trocado por stub para não enviar)
class TestAvisoCreditos:
    def test_aviso_uma_vez_por_mes(self, emp):
        import sys
        sys.path.insert(0, "/app/backend")
        import server  # noqa
        oid = emp["c"]["office_id"]
        enviados = []

        async def fake_send(to, subject, html, **kw):
            enviados.append((to, subject, html))
            return True

        sub_ant = db.subscriptions.find_one({"office_id": oid})
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "cancelada_em": None, "plano": next(iter(server._cob.LIMITE_MES)), "usos_extras": 0}}, upsert=True)
        orig_send, orig_usados = server.send_email, server._cob.creditos_usados_mes
        lim = server._cob.LIMITE_MES[next(iter(server._cob.LIMITE_MES))]

        async def fake_usados(_db, o):
            return lim if o == oid else await orig_usados(_db, o)

        server.send_email, server._cob.creditos_usados_mes = fake_send, fake_usados
        server.PUBLIC_BASE["url"] = server.PUBLIC_BASE["url"] or "https://exemplo.test"  # o aviso só sai com o endereço público conhecido
        k = f"cred20:{oid}:{datetime.now(server.TZ).strftime('%Y-%m')}"
        orig_db = server.db
        try:
            async def run():
                from motor.motor_asyncio import AsyncIOMotorClient
                real = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

                class W:
                    def __init__(s, c): s.c = c
                    def find(s, q, p=None): return s.c.find({**q, "office_id": oid}, p)  # só o escritório TEST_
                    def __getattr__(s, n): return getattr(s.c, n)

                class P:
                    def __getattr__(s, n): return W(real.subscriptions) if n == "subscriptions" else getattr(real, n)
                server.db = P()
                await server._aviso_creditos_once()
                await server._aviso_creditos_once()
            asyncio.run(run())
            assert len(enviados) == 1, enviados
            assert enviados[0][0].endswith("@exemplo.com")
            assert db.lembretes_enviados.find_one({"_id": k})
            assert "/adicionais" in enviados[0][2]
            emp["aviso_html"] = enviados[0][2]
            print("HTML:", enviados[0][2][:400])
        finally:
            server.send_email, server._cob.creditos_usados_mes = orig_send, orig_usados
            server.db = orig_db
            db.lembretes_enviados.delete_one({"_id": k})
            if sub_ant:
                db.subscriptions.replace_one({"office_id": oid}, sub_ant)
            else:
                db.subscriptions.delete_one({"office_id": oid})
