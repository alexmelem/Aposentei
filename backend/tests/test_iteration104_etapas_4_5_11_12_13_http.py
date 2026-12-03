"""Iteration 104: reteste da importação (iter 103) + Etapas 4, 5, 11, 12 e 13 via URL pública."""
import hashlib
import io
import json
import os
import uuid
import zipfile

import pytest
import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l and not l.startswith("#"))
BASE = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/") + "/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
MOTIVO = "Revisamos a carta de concessão e a hipótese com maior diferença justifica o pedido."
S = {}


def _canon(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def _signup(tag):
    email = f"test_it104_{tag}_{uuid.uuid4().hex[:6]}@example.org"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Senha12345!", "name": f"TEST It104 {tag}", "phone": "11987654321", "accept_terms": True})
    assert r.status_code == 200, r.text
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["owner_email"], h = _signup("own")
    oid = requests.post(f"{BASE}/offices", json={"name": "TEST It104", "kind": "escritorio"}, headers=h).json()["office_id"]
    S["oid"], S["h"] = oid, {**h, "X-Office-Id": oid}
    S["admin"] = _login("equipe@inssfacil.com", "EquipeINSS2026")
    S["desat"] = _login("test_owner_desat@exemplo.com", "Teste123!")
    S["apoio_email"], ah = _signup("apo")
    tok = requests.post(f"{BASE}/office/invites", json={"email": S["apoio_email"], "role": "apoio"}, headers=S["h"]).json()["invite_token"]
    assert requests.post(f"{BASE}/offices/invites/{tok}/accept", headers=ah).status_code == 200
    S["ah"] = {**ah, "X-Office-Id": oid}
    S["norm_items"] = []
    yield
    for iid in S["norm_items"]:
        DB.norm_items.delete_one({"item_id": iid})
    for c in ("artifact_versions", "artifacts", "case_events", "office_cases", "office_members", "case_parties", "share_consents", "share_links", "credit_grants",
              "consumos", "invoice_lines", "billing_orders", "subscriptions", "conflict_log", "offices", "read_log"):
        DB[c].delete_many({"office_id": oid})
    DB.case_heads.delete_one({"_id": f"conf:{oid}"})
    for e in (S["owner_email"], S["apoio_email"]):
        DB.users.delete_one({"email": e})


def _case(title):
    r = requests.post(f"{BASE}/office/cases", json={"title": title}, headers=S["h"])
    assert r.status_code == 200, r.text
    return r.json()["case_id"]


def _package(cid):
    con = requests.post(f"{BASE}/office/cases/{cid}/consent", json={"titular_nome": "TEST Titular", "destinatario": "Escritório Y", "finalidade": "Encaminhar o caso ao parceiro", "aceite": True}, headers=S["h"])
    assert con.status_code == 200, con.text
    pk = requests.post(f"{BASE}/office/cases/{cid}/package", json={"consent_id": con.json()["consent_id"]}, headers=S["h"])
    assert pk.status_code == 200, pk.text
    d = requests.get(f"{BASE}/share/{pk.json()['token']}")
    assert d.status_code == 200
    return d.content


def _zip(files: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    return out.getvalue()


def _import(data, h=None):
    return requests.post(f"{BASE}/office/import", files={"file": ("p.zip", data, "application/zip")}, headers=h or S["h"])


# ---- Reteste iteração 103: importação
class TestImportRetest:
    def test_valid_import_200_and_signature_present(self):
        cid = _case("TEST_Pkg104")
        assert requests.post(f"{BASE}/office/cases/{cid}/versions", json={"artifact_type": "calculo", "content": {"rmi": 1234.5}, "memory": {"p": [1]}, "norm_version": "EC103"}, headers=S["h"]).status_code == 200
        S["pkg"] = _package(cid)
        m = json.loads(zipfile.ZipFile(io.BytesIO(S["pkg"])).read("manifesto.json"))
        assert isinstance(m.get("assinatura"), str) and len(m["assinatura"]) >= 32
        r = _import(S["pkg"])
        assert r.status_code == 200, r.text
        assert len(r.json()["versoes"]) == 1

    def test_manifest_items_without_nome_sha_422(self):
        z = _zip({"manifesto.json": json.dumps({"consent_id": "x", "arquivos": [{"foo": 1}]}), "documentos/consentimento.json": "{}"})
        r = _import(z)
        assert r.status_code == 422, r.text
        assert r.json()["detail"] == "manifesto_invalido"
        z2 = _zip({"manifesto.json": json.dumps({"consent_id": "x", "arquivos": "nope"}), "documentos/consentimento.json": "{}"})
        assert _import(z2).status_code == 422

    def test_forged_package_recomputed_sha_422(self):
        src = zipfile.ZipFile(io.BytesIO(S["pkg"]))
        files = {n: src.read(n) for n in src.namelist()}
        m = json.loads(files["manifesto.json"])
        for n in list(files):
            if n.startswith("artefatos/"):
                files[n] = files[n].replace(b"1234.5", b"9999.9")
        m["arquivos"] = [{"nome": f["nome"], "sha256": hashlib.sha256(files[f["nome"]]).hexdigest()} for f in m["arquivos"]]
        m["sha256_conjunto"] = hashlib.sha256(_canon(m["arquivos"]).encode()).hexdigest()
        files["manifesto.json"] = _canon(m).encode()
        r = _import(_zip(files))
        assert r.status_code == 422, r.text
        assert "assinatura_invalida" in json.dumps(r.json())
        m.pop("assinatura")
        files["manifesto.json"] = _canon(m).encode()
        assert _import(_zip(files)).status_code == 422

    def test_empty_package_422(self):
        cid = _case("TEST_PkgVazio104")
        r = _import(_package(cid))
        assert r.status_code == 422, r.text
        assert r.json()["detail"] == "pacote_vazio"


# ---- Etapa 4: base normativa
class TestNormas:
    @pytest.mark.skip(reason="Prompt 4 regravado: valores oficiais retirados do código e da carga; sem insumo a base recusa com lacuna")
    def test_teto_2025(self):
        r = requests.get(f"{BASE}/normas/teto", params={"competencia": "2025-03"}, headers=S["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["valor"] == "8157.41" and j["norma"] and j["versao"].startswith("base-")

    def test_teto_lacuna(self):
        r = requests.get(f"{BASE}/normas/teto", params={"competencia": "2023-05"}, headers=S["h"])
        assert r.status_code == 422
        assert r.json()["detail"] == {"lacuna": "teto", "faltam": ["2023-05"]}

    def test_quarantine_then_approve(self):
        r = requests.post(f"{BASE}/admin/normas", json={"serie": "teto", "inicio": "2026-01", "fim": None, "valor": "9000.00", "norma": "TEST_norma it104"}, headers=S["admin"])
        assert r.status_code == 200, r.text
        iid = r.json()["item_id"]
        S["norm_items"].append(iid)
        assert r.json()["status"] == "quarentena"
        g = requests.get(f"{BASE}/normas/teto", params={"competencia": "2026-02"}, headers=S["h"])
        assert g.status_code == 422 and g.json()["detail"]["lacuna"] == "teto"
        q = requests.get(f"{BASE}/admin/normas/quarentena", headers=S["admin"])
        assert q.status_code == 200 and any(x["item_id"] == iid for x in q.json())
        a = requests.post(f"{BASE}/admin/normas/{iid}/aprovar", headers=S["admin"])
        assert a.status_code == 200, a.text
        ver = a.json()["versao"]
        try:
            g2 = requests.get(f"{BASE}/normas/teto", params={"competencia": "2026-02"}, headers=S["h"])
            assert g2.status_code == 200, g2.text
            assert g2.json()["valor"] == "9000.00" and g2.json()["versao"] == ver and g2.json()["item_id"] == iid
            assert requests.post(f"{BASE}/admin/normas/{iid}/aprovar", headers=S["admin"]).status_code == 404
        finally:
            DB.norm_items.delete_one({"item_id": iid})
        assert requests.get(f"{BASE}/normas/teto", params={"competencia": "2026-02"}, headers=S["h"]).status_code == 422

    def test_norma_required_and_non_admin(self):
        r = requests.post(f"{BASE}/admin/normas", json={"serie": "teto", "inicio": "2026-01", "valor": "9000.00"}, headers=S["admin"])
        assert r.status_code == 422
        r2 = requests.post(f"{BASE}/admin/normas", json={"serie": "teto", "inicio": "2026-01", "valor": "9000.00", "norma": "   "}, headers=S["admin"])
        if r2.status_code == 200:  # BUG: item gravado quebra _load_base (500 em toda a base) até ser apagado
            iid = r2.json()["item_id"]
            broken = requests.get(f"{BASE}/normas/teto", params={"competencia": "2025-03"}, headers=S["h"]).status_code
            DB.norm_items.delete_one({"item_id": iid})
            pytest.fail(f"norma só com espaços aceita (200); GET /normas/teto enquanto o item existia -> {broken}")
        nd = requests.post(f"{BASE}/admin/normas", json={"serie": "teto", "inicio": "2026-01", "valor": "9000.00", "norma": "teste"}, headers=S["h"])
        assert nd.status_code == 403
        assert requests.get(f"{BASE}/admin/normas/quarentena", headers=S["h"]).status_code == 403


# ---- Etapa 5: motor
SAL = {"salarios": [{"competencia": "2024-12", "valor": "9000.00"}, {"competencia": "2025-01", "valor": "5000"}]}


class TestMotor:
    @pytest.mark.skip(reason="Prompt 4 regravado: valores oficiais retirados do código e da carga; sem insumo a base recusa com lacuna")
    def test_media_teto_owner_desat(self):
        r = requests.post(f"{BASE}/office/calculos", json={"regra": "media_com_teto_por_competencia", "entradas": SAL}, headers=S["desat"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["resultado"] == "6393.01"
        ln = {x["competencia"]: x for x in j["memoria"]["linhas"]}
        assert ln["2024-12"]["excedente"] == "1213.98" and ln["2024-12"]["teto"] == "7786.02"
        assert "versao" not in j

    def test_valor_null_lacuna(self):
        r = requests.post(f"{BASE}/office/calculos", json={"regra": "media_com_teto_por_competencia", "entradas": {"salarios": [{"competencia": "2025-01", "valor": None}]}}, headers=S["h"])
        assert r.status_code == 422 and r.json()["detail"]["lacuna"] == "salario_de_contribuicao"

    def test_juros_lacuna(self):
        r = requests.post(f"{BASE}/office/calculos", json={"regra": "juros_simples_por_faixa", "entradas": {"valor": "1000", "inicio": "2025-01", "fim": "2025-03"}}, headers=S["h"])
        assert r.status_code == 422 and r.json()["detail"]["lacuna"] == "juros_mora"

    @pytest.mark.skip(reason="Prompt 4 regravado: valores oficiais retirados do código e da carga; sem insumo a base recusa com lacuna")
    def test_with_case_records_version(self):
        cid = _case("TEST_Calc104")
        r = requests.post(f"{BASE}/office/calculos", json={"regra": "media_com_teto_por_competencia", "entradas": SAL, "case_id": cid}, headers=S["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        v = DB.artifact_versions.find_one({"version_id": j["versao"]["version_id"]}, {"_id": 0})
        assert v and v["artifact_type"] == "calculo" and v["norm_version"] == j["versao_base"] and v["memory"]["resultado"] == "6393.01"

    def test_bad_inputs_not_500(self):
        for e in ({"salarios": "abc"}, {"salarios": ["x"]}, {"salarios": [{"valor": "1"}]}, {}):
            r = requests.post(f"{BASE}/office/calculos", json={"regra": "media_com_teto_por_competencia", "entradas": e}, headers=S["h"])
            assert r.status_code == 422, f"{e} -> {r.status_code} {r.text[:200]}"
        assert requests.post(f"{BASE}/office/calculos", json={"regra": "xx", "entradas": {}}, headers=S["h"]).status_code == 422

    def test_juros_periodo_invalido_nao_vira_zero(self):
        for e in ({"valor": "1000", "inicio": "2025-03", "fim": "2025-01"}, {"valor": "1000", "inicio": "abc", "fim": "2025-01"}):
            r = requests.post(f"{BASE}/office/calculos", json={"regra": "juros_simples_por_faixa", "entradas": e}, headers=S["h"])
            assert r.status_code == 422, f"{e} -> {r.status_code} {r.text[:160]}"


# ---- Etapa 11: indicadores
def test_cnis_indicadores():
    r = requests.post(f"{BASE}/office/cnis/indicadores", json={"linhas": [{"competencia": "2020-01", "remuneracao": "1000", "indicadores": "PEXT ZZQ"},
                                                                         {"competencia": "2021-01", "remuneracao": "1500", "indicadores": "IREC-LC123"}]}, headers=S["h"])
    assert r.status_code == 200, r.text
    j = r.json()
    a = {x["ano"]: x for x in j["anos"]}
    assert a["2020"]["total"] is None and set(a["2020"]["bloqueado_por"]) == {"PEXT", "ZZQ"} and a["2020"]["meses"] == 1
    assert a["2021"]["total"] == "1500" and a["2021"]["meses"] == 1
    assert "ZZQ" in j["desconhecidas"]
    assert requests.post(f"{BASE}/office/cnis/indicadores", json={"linhas": [{"competencia": None}]}, headers=S["h"]).status_code == 422
    assert requests.post(f"{BASE}/office/cnis/indicadores", json={"linhas": [{"competencia": "2020-01", "indicadores": 123}]}, headers=S["h"]).status_code == 422


# ---- Etapa 12: pagamento
def _pg(body):
    r = requests.post(f"{BASE}/office/pagamento/apurar", json=body, headers=S["h"])
    return r


class TestPagamento:
    def test_desconto_regular(self):
        r = _pg({"devido": {"2025-01": "1500"}, "creditado": {"2025-01": "1350"}, "descontos": {"2025-01": "150"}})
        assert r.status_code == 200 and r.json()["situacao"] == "regular", r.text

    def test_credito_ausente(self):
        assert _pg({"devido": {"2025-01": "1500"}, "creditado": {}}).json()["situacao"] == "dados_insuficientes"
        j = _pg({"devido": {"2025-01": "1500"}, "creditado": {}, "fonte_completa": True}).json()
        assert j["situacao"] == "nunca_pago" and j["linhas"][0]["diferenca"] == "1500"

    def test_retroativo(self):
        j = _pg({"devido": {"2025-01": "1500"}, "creditado": {"2025-01": "1500"}, "retroativo": {"devido": "6000", "creditado": None}}).json()
        assert j["situacao"] == "retroativo_ausente"

    def test_vazio(self):
        j = _pg({}).json()
        assert j["situacao"] == "sem_competencias" and j["entrega"] is True

    @pytest.mark.skip(reason="Prompt 4 regravado: valores oficiais retirados do código e da carga; sem insumo a base recusa com lacuna")
    def test_prazo(self):
        r = _pg({"prazo": {"termo_inicial": "ciencia_da_decisao", "data_termo": "2025-01-02"}})
        assert r.status_code == 200, r.text
        p = r.json()["prazo"]
        assert p["vencimento"] == "2025-02-03" and p["vencido"] is True and p["bloqueia"] is False and p["termo_inicial"] == "ciencia_da_decisao"
        assert _pg({"prazo": {"termo_inicial": "xx", "data_termo": "2025-01-02"}}).status_code == 422

    def test_cessacao_precedencia(self):
        j = _pg({"devido": {"2025-01": "1000", "2025-02": "1000"}, "creditado": {"2025-01": "900", "2025-02": "1000"}, "cessacao": "2025-01"}).json()
        assert j["situacao"] == "pagamento_apos_cessacao"

    @pytest.mark.skip(reason="Prompt 4 regravado: valores oficiais retirados do código e da carga; sem insumo a base recusa com lacuna")
    def test_prazo_ponto_facultativo_e_feriado_movel(self):
        p = _pg({"prazo": {"termo_inicial": "publicacao", "data_termo": "2025-01-31"}}).json()["prazo"]
        assert p["vencimento"] == "2025-03-03"  # domingo prorroga; segunda de Carnaval é ponto facultativo e não prorroga
        p2 = _pg({"prazo": {"termo_inicial": "publicacao", "data_termo": "2025-03-19"}}).json()["prazo"]
        assert p2["vencimento"] == "2025-04-22"  # Paixão (calculada) + fim de semana + Tiradentes

    def test_bad_values_not_500(self):
        assert _pg({"devido": {"2025-01": "abc"}}).status_code == 422
        assert _pg({"devido": {"2025-01": "1"}, "creditado": {"2025-01": "1"}, "retroativo": {"devido": "x"}}).status_code == 422


# ---- Etapa 13: revisão
DOC = {"documentos": ["carta_de_concessao"]}


class TestRevisao:
    def test_hipoteses(self):
        j = requests.get(f"{BASE}/revisao/hipoteses", headers=S["h"]).json()
        assert len(j["hipoteses"]) == 13 and len(j["estados"]) == 5

    def test_mapa_order_no_total(self):
        dados = {"R1": {**DOC, "valor_atual": "1000", "valor_revisto": "1100"}, "R2": {**DOC, "valor_atual": "1000", "valor_revisto": "1500"},
                 "R3": {**DOC, "valor_atual": "1000", "valor_revisto": "950"}}
        r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": dados}, headers=S["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert [h["id"] for h in j["hipoteses"][:3]] == ["R2", "R1", "R3"]
        assert "total" not in j and j["concluido"] is False and j["riscos"] == ["R3"]
        S["dados_rv"] = dados

    def test_decisao_curta_422(self):
        r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": S["dados_rv"], "decisao": {"escolha": "pedir", "motivo": "curto"}}, headers=S["h"])
        assert r.status_code == 422

    def test_decisao_grava_versao(self):
        cid = _case("TEST_Rev104")
        r = requests.post(f"{BASE}/office/revisao/mapa", json={"dados": S["dados_rv"], "case_id": cid, "decisao": {"escolha": "pedir", "motivo": MOTIVO}}, headers=S["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["concluido"] is True and j["versao"]["version"] == 1
        v = DB.artifact_versions.find_one({"version_id": j["versao"]["version_id"]}, {"_id": 0})
        assert v["artifact_type"] == "mapa_revisao" and v["content"]["decisao"]["motivo"] == MOTIVO

    def test_consumidor(self):
        cli = _login("teste@inssfacil.com", "teste123")
        j = requests.post(f"{BASE}/revisao/consumidor", json={"dados": {}}, headers=cli).json()
        assert len(j["hipoteses"]) == 12 and "decisao" not in j and j["estorno"] is True
        j2 = requests.post(f"{BASE}/revisao/consumidor", json={"dados": {"R1": {**DOC, "valor_atual": "1000", "valor_revisto": "1100"}}}, headers=cli).json()
        assert j2["estorno"] is False and j2["inconclusivo"] is False


# ---- Papel apoio
def test_apoio_forbidden_everywhere():
    calls = [("office/calculos", {"regra": "media_com_teto_por_competencia", "entradas": SAL}), ("office/cnis/indicadores", {"linhas": []}),
             ("office/pagamento/apurar", {}), ("office/revisao/mapa", {"dados": {}})]
    for path, body in calls:
        r = requests.post(f"{BASE}/{path}", json=body, headers=S["ah"])
        assert r.status_code == 403, f"{path} -> {r.status_code}"


def test_sem_carga_oficial_base_recusa_com_lacuna():
    import requests as _r
    t = _r.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}).json()["session_token"]
    r = _r.get(f"{BASE}/normas/teto_contribuicao", params={"competencia": "2025-03"}, headers={"Authorization": f"Bearer {t}"})
    assert r.status_code == 422 and r.json()["detail"]["faltam"] == ["2025-03"]
    m = _r.get(f"{BASE}/normas/insumos-faltantes", headers={"Authorization": f"Bearer {t}"}).json()
    assert "teto_contribuicao" in m["series_sem_carga"] and m["faltam"]
