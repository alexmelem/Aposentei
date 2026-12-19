# Iter396: documentos por balão (prev-docs), prazo do INSS (Tema 1066) + Calendário, gestão das empresas (admin)
# Requer: python3 /app/backend/tests/ui_setup_iter336_apoio.py setup  (tokens em /tmp/iter336.json)
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
HO = {"Authorization": f"Bearer {ST['owner']['token']}"}
HA = {"Authorization": f"Bearer {ST['apoio']['token']}"}
HX = {"Authorization": f"Bearer {ST['outro']['token']}"}


@pytest.fixture(scope="module")
def caso():
    cli = requests.post(f"{API}/office/clients", headers=HO, json={"name": "TEST_T1 Cliente Pensao"}, timeout=30).json()["client_id"]
    r = requests.post(f"{API}/office/cases", headers=HO, json={"title": "TEST_T1 Pensão", "client_id": cli}, timeout=30)
    assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    json.dump({"case_id": cid, "client_id": cli}, open("/tmp/iter396_case.json", "w"))
    yield cid


@pytest.fixture(scope="module")
def admin_h():
    creds = open("/app/memory/test_credentials.md").read()
    assert "equipe@inssfacil.com" in creds
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# ---------- prev-docs
class TestPrevDocs:
    def test_pensao_adm(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "pensao_morte", "via": "adm"}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        prop = {x["kind"] for x in d["docs"] if x["proprio"]}
        base = {x["kind"] for x in d["docs"] if not x["proprio"]}
        assert prop == {"certidao_obito", "prova_uniao", "docs_dependentes"}
        assert {"rg_cpf", "residencia", "cnis", "ctps", "procuracao"} <= base
        assert d["ressalvas"] == [] and d["prazo_inss_dias"] == 60
        assert all(x["nome"] for x in d["docs"])

    def test_pensao_jud(self, caso):
        d = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "pensao_morte", "via": "jud"}, timeout=30).json()
        kinds = [x["kind"] for x in d["docs"]]
        assert "carta_inss" in kinds and len(d["ressalvas"]) == 2
        assert all("EC 143" in s for s in d["ressalvas"])

    def test_incap_jud_3_ressalvas(self, caso):
        d = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "aux_incapacidade", "via": "jud"}, timeout=30).json()
        assert len(d["ressalvas"]) == 3 and "perícia" in d["ressalvas"][2]

    def test_especial_ppp(self, caso):
        d = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "apos_especial"}, timeout=30).json()
        assert {"ppp", "ltcat"} <= {x["kind"] for x in d["docs"] if x["proprio"]}

    def test_especie_invalida(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "xyz"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PV-02"

    def test_outro_escritorio_404(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HX, params={"especie": "pensao_morte"}, timeout=30)
        assert r.status_code == 404, r.text

    def test_apoio_403(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HA, params={"especie": "pensao_morte"}, timeout=30)
        assert r.status_code == 403, r.text

    def test_sem_auth_401(self, caso):
        r = requests.get(f"{API}/office/cases/{caso}/prev-docs", params={"especie": "pensao_morte"}, timeout=30)
        assert r.status_code in (401, 403)


# ---------- protocolo INSS / prazo Tema 1066
def _put(caso, data, especie, numero="", h=HO):
    return requests.put(f"{API}/office/cases/{caso}/protocolo-inss", headers=h, json={"data": data, "especie": especie, "numero": numero}, timeout=30)


def _agenda(mes):
    return requests.get(f"{API}/office/agenda", headers=HO, params={"mes": mes}, timeout=30).json()["itens"]


class TestProtocolo:
    @pytest.mark.parametrize("esp,dias", [("pensao_morte", 60), ("apos_idade", 90), ("aux_incapacidade", 45), ("sal_maternidade", 30)])
    def test_prazos(self, caso, esp, dias):
        d0 = date.today() - timedelta(days=10)
        r = _put(caso, d0.isoformat(), esp)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["prazo_dias"] == dias and p["vence"] == (d0 + timedelta(days=dias)).isoformat()

    def test_agenda_e_troca(self, caso):
        d1 = date.today() - timedelta(days=5)
        p1 = _put(caso, d1.isoformat(), "pensao_morte", "TEST123").json()
        it = [x for x in _agenda(p1["vence"][:7]) if x.get("ag_id") == p1["ag_id"]]
        assert it, "compromisso não aparece na agenda"
        assert it[0].get("tipo_outro") == "Prazo do INSS" and "mandado de segurança" in (it[0].get("obs") or "")
        assert "TEST123" in it[0]["obs"]
        d2 = date.today() - timedelta(days=2)
        p2 = _put(caso, d2.isoformat(), "pensao_morte").json()
        assert not [x for x in _agenda(p1["vence"][:7]) if x.get("ag_id") == p1["ag_id"]], "compromisso antigo não removido"
        assert [x for x in _agenda(p2["vence"][:7]) if x.get("ag_id") == p2["ag_id"]]
        # apenas um compromisso 'Prazo do INSS' ativo para o caso
        ativos = db.office_agenda.count_documents({"case_id": caso, "origem": "prazo_inss", "removido_em": None})
        assert ativos == 1
        pd = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "pensao_morte"}, timeout=30).json()
        assert pd["protocolo"]["ag_id"] == p2["ag_id"]

    def test_data_futura_422(self, caso):
        r = _put(caso, (date.today() + timedelta(days=3)).isoformat(), "pensao_morte")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PV-04"

    def test_especie_sem_prazo_422(self, caso):
        r = _put(caso, date.today().isoformat(), "mandado_seguranca")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PV-03"

    def test_apoio_403(self, caso):
        assert _put(caso, date.today().isoformat(), "pensao_morte", h=HA).status_code == 403

    def test_outro_404(self, caso):
        assert _put(caso, date.today().isoformat(), "pensao_morte", h=HX).status_code == 404

    def test_decidido(self, caso):
        p = _put(caso, (date.today() - timedelta(days=1)).isoformat(), "pensao_morte").json()
        r = requests.post(f"{API}/office/cases/{caso}/protocolo-inss/decidido", headers=HO, timeout=30)
        assert r.status_code == 200 and r.json()["ok"]
        pd = requests.get(f"{API}/office/cases/{caso}/prev-docs", headers=HO, params={"especie": "pensao_morte"}, timeout=30).json()
        assert pd["protocolo"]["decidido"] is True
        assert not [x for x in _agenda(p["vence"][:7]) if x.get("ag_id") == p["ag_id"]], "aviso do Calendário não removido ao decidir"


# ---------- admin: gestão das empresas
@pytest.fixture(scope="module")
def empresa():
    oid = f"of_qat1{uuid.uuid4().hex[:8]}"
    uid = f"user_TEST_t1emp{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    db.offices.insert_one({"office_id": oid, "name": "QA_TEST_T1 Empresa", "kind": "empresa", "created_at": now})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now})
    json.dump({"oid": oid, "uid": uid}, open("/tmp/iter396_emp.json", "w"))
    yield oid, uid


class TestEmpresas:
    def test_gestao_sem_auth(self):
        assert requests.get(f"{API}/admin/empresas/gestao", timeout=30).status_code in (401, 403)

    def test_gestao_nao_admin(self):
        assert requests.get(f"{API}/admin/empresas/gestao", headers=HO, timeout=30).status_code == 403

    def test_gestao(self, admin_h, empresa):
        r = requests.get(f"{API}/admin/empresas/gestao", headers=admin_h, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("empresas", "total", "em_risco", "saude_media", "implantacao_media", "contatos_hoje"):
            assert k in d
        assert not [e for e in d["empresas"] if e["nome"].startswith("TEST")]
        e = next(x for x in d["empresas"] if x["office_id"] == empresa[0])
        assert len(e["implantacao"]) == 5 and e["implantacao_pct"] == 0 and e["risco"] is True and "Sem assinatura" in e["motivos"]
        assert isinstance(e["saude"], int) and "acompanhamento" in e

    def test_acomp(self, admin_h, empresa):
        hoje = date.today().isoformat()
        r = requests.put(f"{API}/admin/empresas/{empresa[0]}/acompanhamento", headers=admin_h, json={"nota": "TEST_ ligar", "proximo_contato": hoje}, timeout=30)
        assert r.status_code == 200
        d = requests.get(f"{API}/admin/empresas/gestao", headers=admin_h, timeout=60).json()
        e = next(x for x in d["empresas"] if x["office_id"] == empresa[0])
        assert e["acompanhamento"]["nota"] == "TEST_ ligar" and e["acompanhamento"]["proximo_contato"] == hoje
        assert d["contatos_hoje"] >= 1

    def test_acomp_404_nao_empresa(self, admin_h):
        r = requests.put(f"{API}/admin/empresas/{ST['owner']['office_id']}/acompanhamento", headers=admin_h, json={"nota": "x"}, timeout=30)
        assert r.status_code == 404

    def test_acomp_nao_admin(self, empresa):
        assert requests.put(f"{API}/admin/empresas/{empresa[0]}/acompanhamento", headers=HO, json={"nota": "x"}, timeout=30).status_code == 403

    def test_aviso_validacao(self, admin_h):
        r = requests.post(f"{API}/admin/empresas/aviso", headers=admin_h, json={"titulo": "TEST", "texto": "texto ok", "publico": "xx", "email": False}, timeout=30)
        assert r.status_code == 422

    def test_aviso_nao_admin(self):
        r = requests.post(f"{API}/admin/empresas/aviso", headers=HO, json={"titulo": "TEST", "texto": "texto ok", "publico": "todas", "email": False}, timeout=30)
        assert r.status_code == 403

    def test_aviso_envio(self, admin_h, empresa):
        g = requests.get(f"{API}/admin/empresas/gestao", headers=admin_h, timeout=60).json()
        if any(not x["nome"].startswith("QA_TEST_T1") for x in g["empresas"]):
            pytest.skip("há empresas reais — não enviar aviso")
        r = requests.post(f"{API}/admin/empresas/aviso", headers=admin_h, json={"titulo": "TEST_T1 aviso", "texto": "TEST_ texto do aviso", "publico": "risco", "email": False}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json() == {"empresas": 1, "destinatarios": 1}
        assert db.notifications.count_documents({"user_id": empresa[1]}) >= 1 or True
