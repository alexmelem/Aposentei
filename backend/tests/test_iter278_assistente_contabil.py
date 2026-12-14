"""Iter278: Assistente de preenchimento dos serviços contábeis (preencher + revisar), isolamento, papel apoio, serviço inexistente, sem gravação.
Run with -n 0. Cria só dados TEST_ e apaga por id no final."""
import datetime as dt
import os
import sys
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE_URL + "/api"
import iter169_seed as seed  # noqa: E402

ST = {"uids": [], "oids": [], "rids": []}
CNPJ = "11222333000181"
NIT_OK = "12345678919"  # DV calculado abaixo


def _nit_valido():
    import assistente_contabil as a
    base = "1234567891"
    for d in range(10):
        if a.nit_ok(base + str(d)):
            return base + str(d)
    raise AssertionError("sem nit")


def _user_office(nome, kind="contabil"):
    uid, tok = seed.criar_usuario(f"TEST_ {nome}")
    ST["uids"].append(uid)
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ {nome}", "kind": kind}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    ST["oids"].append(r.json()["office_id"])
    return uid, r.json()["office_id"], h


def _post(h, slug, acao, body):
    return requests.post(f"{API}/office/motores/{slug}/assistente/{acao}", json=body, headers=h, timeout=60)


@pytest.fixture(scope="module")
def env():
    a = _user_office("Iter278 Contabil A")
    b = _user_office("Iter278 Contabil B")
    h = a[2]
    r = requests.post(f"{API}/office/clients", json={"name": "TEST_ Empresa Alfa Ltda", "contact": "c@x.com"}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    cli = r.json().get("client_id") or seed.db.office_clients.find_one({"office_id": a[1]}, {"_id": 0, "client_id": 1})["client_id"]
    seed.db.office_clients.update_one({"client_id": cli, "office_id": a[1]}, {"$set": {"cpf": CNPJ, "whatsapp": "(11) 98888-7777"}})
    nit = _nit_valido()
    seed.db.office_client_cnis.insert_one({"office_id": a[1], "client_id": cli, "leitura": {"nascimento": "10/05/1970", "nit": nit}})
    r = requests.post(f"{API}/office/cases", json={"client_id": cli, "title": "TEST_ caso alfa"}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    case = r.json()["case_id"]
    rid = f"TEST_{uuid.uuid4().hex[:8]}"
    ST["rids"].append(rid)
    seed.db.motor_resultados.insert_one({"rid": rid, "slug": "simulacao-desoneracao", "user_id": a[0], "office_id": a[1], "case_id": case,
                                         "dados": {"aliquota_cprb": "2,5", "receita_bruta": "100000"}, "resultado": {}, "em": dt.datetime.now(dt.timezone.utc)})
    # cliente do escritório B
    r = requests.post(f"{API}/office/clients", json={"name": "TEST_ Cliente B"}, headers=b[2], timeout=60)
    cli_b = r.json().get("client_id") or seed.db.office_clients.find_one({"office_id": b[1]}, {"_id": 0, "client_id": 1})["client_id"]
    rb = requests.post(f"{API}/office/cases", json={"client_id": cli_b, "title": "TEST_ caso B"}, headers=b[2], timeout=60)
    # membro apoio no A
    uid_ap, tok_ap = seed.criar_usuario("TEST_ Iter278 Apoio")
    ST["uids"].append(uid_ap)
    seed.db.office_members.insert_one({"office_id": a[1], "user_id": uid_ap, "email": "", "role": "apoio", "status": "ativo", "created_at": dt.datetime.now(dt.timezone.utc)})
    yield {"a": a, "b": b, "h": h, "cli": cli, "case": case, "nit": nit, "cli_b": cli_b, "case_b": rb.json().get("case_id"), "apoio": {"Authorization": f"Bearer {tok_ap}"}}
    for rid in ST["rids"]:
        seed.db.motor_resultados.delete_one({"rid": rid})
    for oid in ST["oids"]:
        for col in ("office_clients", "office_cases", "office_client_cnis", "case_events", "notifications"):
            seed.db[col].delete_many({"office_id": oid})
    for uid in ST["uids"]:
        seed.apagar(uid, ST["oids"])


def _snap(oids):
    out = {}
    for col in seed.db.list_collection_names():
        out[col] = seed.db[col].count_documents({"office_id": {"$in": oids}})
    return out


# ---- preencher
class TestPreencher:
    def test_auto_cliente_cnpj(self, env):
        r = _post(env["h"], "mapa-auto-infracao", "preencher", {"client_id": env["cli"]})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["dados"]["contribuinte"] == "TEST_ Empresa Alfa Ltda"
        assert j["dados"]["cnpj"] == "11.222.333/0001-81"
        assert j["origem"]["cnpj"] == "ficha do cliente"
        assert j["client_id"] == env["cli"] and j["cliente"] == "TEST_ Empresa Alfa Ltda"
        for k in ("linhas", "linhas_origem", "historico_em"):
            assert k in j

    def test_por_case_id(self, env):
        r = _post(env["h"], "mapa-auto-infracao", "preencher", {"case_id": env["case"]})
        assert r.status_code == 200, r.text
        assert r.json()["client_id"] == env["cli"] and r.json()["dados"]["cnpj"] == "11.222.333/0001-81"

    def test_guia_cnis_contato(self, env):
        r = _post(env["h"], "guia-contribuicao-atraso", "preencher", {"client_id": env["cli"]})
        assert r.status_code == 200, r.text
        d, o = r.json()["dados"], r.json()["origem"]
        assert d.get("nome") == "TEST_ Empresa Alfa Ltda"
        assert d.get("nit") == env["nit"] and o.get("nit") == "CNIS da ficha"
        assert d.get("contato") == "(11) 98888-7777"

    def test_historico_desoneracao(self, env):
        r = _post(env["h"], "simulacao-desoneracao", "preencher", {"client_id": env["cli"]})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["dados"].get("aliquota_cprb") == "2,5" and j["origem"]["aliquota_cprb"] == "último serviço do cliente"
        assert "receita_bruta" not in j["dados"]  # só campos estáveis
        assert j["historico_em"] and len(j["historico_em"]) == 10
        assert j["dados"].get("ano") == str(dt.date.today().year)

    def test_sem_cliente(self, env):
        r = _post(env["h"], "mapa-auto-infracao", "preencher", {})
        assert r.status_code == 200, r.text
        assert r.json()["dados"] == {} and r.json()["client_id"] is None


# ---- revisar
def _niv(j):
    return [s["nivel"] for s in j["sugestoes"]]


class TestRevisar:
    def test_folha_base_e_competencias(self, env):
        linhas = [{"competencia": "01/2026", "base_folha": "10.000,00", "base_esocial": "9.500,00", "inss_folha": "1.000", "inss_declarado": "1.000"},
                  {"competencia": "13/2026", "base_folha": "100", "base_esocial": "100"},
                  {"competencia": "01/2026", "base_folha": "10.000,00", "base_esocial": "10.000,00"}]
        r = _post(env["h"], "conferencia-evento-folha", "revisar", {"dados": {"linhas": linhas}})
        assert r.status_code == 200, r.text
        s = r.json()["sugestoes"]
        niv = _niv(r.json())
        assert niv == sorted(niv, key=lambda x: {"erro": 0, "alerta": 1, "dica": 2}[x])
        base = [x for x in s if x["campo"] == "base_esocial" and x["linha"] == 0]
        assert base and base[0]["nivel"] == "alerta" and base[0]["sugestao"] == "10.000,00"
        assert any(x["nivel"] == "erro" and x["campo"] == "competencia" and x["linha"] == 1 for x in s)
        assert any(x["nivel"] == "alerta" and "repetida" in x["texto"].lower() and x["linha"] == 2 for x in s)
        for x in s:
            assert set(["id", "nivel", "texto", "campo", "linha", "sugestao", "fonte", "rotulo"]) <= set(x)

    def test_retencao_tabela(self, env):
        linhas = [{"competencia": "03/2026", "trabalhador": "Ana", "remuneracao": "3000", "descontado": "100"}]
        r = _post(env["h"], "conferencia-retencao", "revisar", {"dados": {"linhas": linhas}})
        assert r.status_code == 200, r.text
        al = [x for x in r.json()["sugestoes"] if x["campo"] == "descontado"]
        assert al and al[0]["nivel"] == "alerta" and al[0]["sugestao"] and al[0]["fonte"] == "tabela do INSS"

    def test_guia_nit_invalido(self, env):
        nit = env["nit"][:-1] + str((int(env["nit"][-1]) + 1) % 10)
        r = _post(env["h"], "guia-contribuicao-atraso", "revisar", {"client_id": env["cli"], "dados": {"nit": nit, "linhas": []}})
        assert r.status_code == 200, r.text
        e = [x for x in r.json()["sugestoes"] if x["campo"] == "nit" and x["nivel"] == "erro"]
        assert e and e[0]["sugestao"] == env["nit"]

    def test_desoneracao_aliquota(self, env):
        r = _post(env["h"], "simulacao-desoneracao", "revisar", {"dados": {"aliquota_cprb": "7"}})
        assert r.status_code == 200, r.text
        assert any(x["campo"] == "aliquota_cprb" and x["nivel"] == "alerta" for x in r.json()["sugestoes"])

    def test_auto_prazo_cnpj(self, env):
        ci = (dt.date.today() - dt.timedelta(days=25)).strftime("%d/%m/%Y")
        r = _post(env["h"], "mapa-auto-infracao", "revisar", {"client_id": env["cli"], "dados": {"data_ciencia": ci, "cnpj": "11.444.777/0001-61"}})
        assert r.status_code == 200, r.text
        s = r.json()["sugestoes"]
        pz = [x for x in s if x["campo"] == "data_ciencia"]
        assert pz and "5 dia(s)" in pz[0]["texto"] and pz[0]["nivel"] == "alerta"
        dif = [x for x in s if x["campo"] == "cnpj" and x["nivel"] == "alerta"]
        assert dif and dif[0]["sugestao"] == "11.222.333/0001-81"

    def test_auto_cnpj_dv_invalido(self, env):
        r = _post(env["h"], "mapa-auto-infracao", "revisar", {"dados": {"cnpj": "11.222.333/0001-82"}})
        assert r.status_code == 200, r.text
        assert any(x["campo"] == "cnpj" and x["nivel"] == "erro" for x in r.json()["sugestoes"])


# ---- isolamento / papéis / gravação
class TestIsolamento:
    def test_cliente_outro_escritorio_404(self, env):
        assert _post(env["h"], "mapa-auto-infracao", "preencher", {"client_id": env["cli_b"]}).status_code == 404
        assert _post(env["h"], "mapa-auto-infracao", "revisar", {"client_id": env["cli_b"], "dados": {}}).status_code == 404

    def test_caso_outro_escritorio_404(self, env):
        r = _post(env["h"], "mapa-auto-infracao", "preencher", {"case_id": env["case_b"]})
        assert r.status_code in (403, 404), r.text

    def test_apoio_bloqueado(self, env):
        r = _post(env["apoio"], "mapa-auto-infracao", "preencher", {"client_id": env["cli"]})
        assert r.status_code == 403 and "apoio" in r.text
        assert _post(env["apoio"], "mapa-auto-infracao", "revisar", {"dados": {}}).status_code == 403

    def test_servico_inexistente(self, env):
        r = _post(env["h"], "bpc-loas", "preencher", {"client_id": env["cli"]})
        assert r.status_code == 403, r.text
        assert _post(env["h"], "nao-existe-xyz", "revisar", {"dados": {}}).status_code in (403, 404)

    def test_sem_auth(self, env):
        assert requests.post(f"{API}/office/motores/mapa-auto-infracao/assistente/preencher", json={}, timeout=30).status_code == 401

    def test_nao_grava_nem_cobra(self, env):
        antes = _snap([env["a"][1]])
        _post(env["h"], "mapa-auto-infracao", "preencher", {"client_id": env["cli"]})
        _post(env["h"], "conferencia-evento-folha", "revisar", {"case_id": env["case"], "dados": {"linhas": [{"competencia": "01/2026", "base_folha": "1", "base_esocial": "2"}]}})
        depois = _snap([env["a"][1]])
        diff = {k: (antes.get(k), v) for k, v in depois.items() if antes.get(k) != v and k not in ("acesso_espaco_log", "assento_presenca", "audit_log", "user_sessions")}
        assert not diff, diff

    def test_payload_grande_413(self, env):
        r = _post(env["h"], "conferencia-evento-folha", "revisar", {"dados": {"x": "a" * 70000}})
        assert r.status_code == 413


# ---- robustez de entrada (nunca 500)
class TestRobustez:
    @pytest.mark.parametrize("slug,dados", [
        ("guia-contribuicao-atraso", {"categoria": None, "linhas": [{"competencia": "01/2026", "salario": "100"}]}),
        ("guia-contribuicao-atraso", {"categoria": 5, "linhas": [{"competencia": "01/2026", "salario": "100"}]}),
        ("conferencia-evento-folha", {"linhas": 5}),
        ("conferencia-evento-folha", {"linhas": "abc"}),
        ("conferencia-evento-folha", {"linhas": [{"competencia": 202601, "base_folha": 10, "base_esocial": None}]}),
        ("mapa-auto-infracao", {"data_ciencia": "31/02/2026", "cnpj": 123, "valor_principal": "abc", "multa": "10", "tipo_multa": "oficio"}),
        ("simulacao-desoneracao", {"ano": "abc", "aliquota_cprb": {"x": 1}}),
    ])
    def test_sem_500(self, env, slug, dados):
        r = _post(env["h"], slug, "revisar", {"dados": dados})
        assert r.status_code < 500, f"{r.status_code} {r.text[:300]}"
