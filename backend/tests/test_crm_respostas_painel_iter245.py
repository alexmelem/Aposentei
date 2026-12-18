# Iter245: respostas prontas do WhatsApp (GET/PUT /office/crm/respostas) e painel do funil (GET /office/crm/painel)
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _mk_office(kind, ativar=True):
    uid = f"user_TEST_rp{uuid.uuid4().hex[:6]}"
    mem = f"user_TEST_rm{uuid.uuid4().hex[:6]}"
    t = datetime.now(timezone.utc)
    for u, n in ((uid, "TEST_Dono Painel"), (mem, "TEST_Membro Painel")):
        db.users.insert_one({"user_id": u, "email": f"{u.lower()}@exemplo.com", "name": n, "role": "patient", "created_at": t,
                             "ia_consent_at": t, "ia_consent_versao": "ia-v1-2026-12"})
    tok = _tok(uid)
    r = requests.post(f"{API}/offices", headers=_h(tok), json={"name": f"TEST_RP {kind}", "kind": kind}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    db.office_members.insert_one({"office_id": oid, "user_id": mem, "email": f"{mem.lower()}@exemplo.com", "name": "TEST_Membro Painel",
                                  "role": "advogado", "status": "ativo", "created_at": t})
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 20, "bonus": 0, "quantidade": 20,
                                 "valor_pago": 0.0, "origem": "TEST_iter245", "ativo": True, "expira_em": None, "paid_at": t, "at": t})
    if ativar:
        a = requests.post(f"{API}/office/crm/ativar", headers=_h(tok), timeout=30)
        assert a.status_code == 200, a.text
    return {"uid": uid, "tok": tok, "oid": oid, "mem": mem, "mtok": _tok(mem), "gid": gid}


def _rm_office(d):
    oid = d["oid"]
    cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
    db.office_clients.delete_many({"office_id": oid})
    db.office_crm_contatos.delete_many({"office_id": oid})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.office_crm_cobrancas.delete_many({"office_id": oid})
    db.credit_grants.delete_one({"grant_id": d["gid"]})
    db.office_members.delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid})
    db.users.delete_many({"user_id": {"$in": [d["uid"], d["mem"]]}})


@pytest.fixture(scope="module")
def E():
    d = _mk_office("escritorio")
    yield d
    _rm_office(d)


@pytest.fixture(scope="module")
def C():
    d = _mk_office("contabil")
    yield d
    _rm_office(d)


@pytest.fixture(scope="module")
def EMP():
    d = _mk_office("empresa")
    yield d
    _rm_office(d)


class TestRespostas:
    # padrão por perfil
    def test_padrao_escritorio(self, E):
        r = requests.get(f"{API}/office/crm/respostas", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert [x["titulo"] for x in d["respostas"]][:4] == ["Boas-vindas", "Pedido de documentos", "Agendar conversa", "Documentos recebidos"]
        assert d["espaco"] == "TEST_RP escritorio" and d["pode_editar"] is True
        assert "{nome}" in d["respostas"][0]["texto"] and "{espaco}" in d["respostas"][0]["texto"]

    def test_padrao_contabil_empresa(self, C, EMP):
        c = requests.get(f"{API}/office/crm/respostas", headers=_h(C["tok"]), timeout=30).json()
        e = requests.get(f"{API}/office/crm/respostas", headers=_h(EMP["tok"]), timeout=30).json()
        assert "Documentos do mês" in [x["titulo"] for x in c["respostas"]] and "Guia disponível" in [x["titulo"] for x in c["respostas"]]
        assert "RH" in e["respostas"][0]["texto"] and "Solicitação em andamento" in [x["titulo"] for x in e["respostas"]]

    def test_membro_get_sem_editar_e_put_403(self, E):
        g = requests.get(f"{API}/office/crm/respostas", headers=_h(E["mtok"]), timeout=30)
        assert g.status_code == 200 and g.json()["pode_editar"] is False, g.text
        p = requests.put(f"{API}/office/crm/respostas", headers=_h(E["mtok"]), json={"respostas": [{"titulo": "TEST_x", "texto": "oi oi"}]}, timeout=30)
        assert p.status_code == 403 and p.json()["detail"] == "so_proprietario", p.text

    def test_put_salva_e_get_devolve(self, E):
        body = {"respostas": [{"titulo": "  TEST_Oi  ", "texto": "  Olá {nome}, aqui é {espaco}.  "}, {"titulo": "TEST_Docs", "texto": "Envie o RG"}]}
        p = requests.put(f"{API}/office/crm/respostas", headers=_h(E["tok"]), json=body, timeout=30)
        assert p.status_code == 200, p.text
        g = requests.get(f"{API}/office/crm/respostas", headers=_h(E["mtok"]), timeout=30).json()
        assert g["respostas"] == [{"titulo": "TEST_Oi", "texto": "Olá {nome}, aqui é {espaco}."}, {"titulo": "TEST_Docs", "texto": "Envie o RG"}]

    def test_put_lista_vazia(self, E):
        p = requests.put(f"{API}/office/crm/respostas", headers=_h(E["tok"]), json={"respostas": []}, timeout=30)
        assert p.status_code == 200
        assert requests.get(f"{API}/office/crm/respostas", headers=_h(E["tok"]), timeout=30).json()["respostas"] == []

    @pytest.mark.parametrize("item,n", [({"titulo": "A", "texto": "texto ok"}, 1), ({"titulo": "x" * 41, "texto": "texto ok"}, 1),
                                        ({"titulo": "Ok", "texto": "y" * 1001}, 1), ({"titulo": "Ok", "texto": "texto ok"}, 21)])
    def test_put_validacao(self, E, item, n):
        p = requests.put(f"{API}/office/crm/respostas", headers=_h(E["tok"]), json={"respostas": [item] * n}, timeout=30)
        assert p.status_code == 422, p.text

    def test_put_limites_aceitos(self, E):
        p = requests.put(f"{API}/office/crm/respostas", headers=_h(E["tok"]), json={"respostas": [{"titulo": "x" * 40, "texto": "y" * 1000}] * 20}, timeout=30)
        assert p.status_code == 200, p.text
        assert len(requests.get(f"{API}/office/crm/respostas", headers=_h(E["tok"]), timeout=30).json()["respostas"]) == 20

    def test_crm_inativo_402(self):
        d = _mk_office("escritorio", ativar=False)
        try:
            g = requests.get(f"{API}/office/crm/respostas", headers=_h(d["tok"]), timeout=30)
            p = requests.put(f"{API}/office/crm/respostas", headers=_h(d["tok"]), json={"respostas": []}, timeout=30)
            pn = requests.get(f"{API}/office/crm/painel", headers=_h(d["tok"]), timeout=30)
            assert g.status_code == 402 and p.status_code == 402 and pn.status_code == 402, (g.text, p.text, pn.text)
            assert g.json()["detail"] == "crm_inativo"
        finally:
            _rm_office(d)


def _mes(dt):
    from zoneinfo import ZoneInfo
    return dt.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m")


class TestPainel:
    @pytest.fixture(scope="class")
    def dados(self, E):
        h = _h(E["tok"])
        now = datetime.now(timezone.utc)
        mk = lambda **b: requests.post(f"{API}/office/crm/clientes", headers=h, json=b, timeout=30).json()["client_id"]  # noqa: E731
        ids = {
            "a": mk(name="TEST_A novo triagem", etapa="triagem", honorarios=1000),
            "b": mk(name="TEST_B contratado agora", etapa="documentacao", honorarios=2000),  # contratado_em = agora
            "c": mk(name="TEST_C concluido", etapa="concluido", honorarios=500),
            "d": mk(name="TEST_D antigo contratado", etapa="analise", honorarios=3000),
            "e": mk(name="TEST_E muito antigo", etapa="proposta", honorarios=700),
        }
        # C: criado e contratado há ~2 meses; D: criado há ~4 meses e contratado há ~4 meses; E: criado há 14 meses
        db.office_clients.update_one({"client_id": ids["c"]}, {"$set": {"created_at": now - timedelta(days=62), "contratado_em": now - timedelta(days=62)}})
        db.office_clients.update_one({"client_id": ids["d"]}, {"$set": {"created_at": now - timedelta(days=125), "contratado_em": now - timedelta(days=125), "responsavel": E["mem"]}})
        db.office_clients.update_one({"client_id": ids["e"]}, {"$set": {"created_at": now - timedelta(days=430)}})
        return {"ids": ids, "now": now}

    def test_membro_403(self, E, dados):
        r = requests.get(f"{API}/office/crm/painel", headers=_h(E["mtok"]), timeout=30)
        assert r.status_code == 403 and r.json()["detail"] == "so_proprietario", r.text

    def test_painel_3_meses(self, E, dados):
        r = requests.get(f"{API}/office/crm/painel?meses=3", headers=_h(E["tok"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        now = dados["now"]
        assert len(d["meses"]) == 3 and d["meses"][-1]["mes"] == _mes(now)
        by = {m["mes"]: m for m in d["meses"]}
        cur = by[_mes(now)]
        assert cur["novos"] == 2 and cur["contratados"] == 1 and cur["honorarios"] == 2000, cur
        assert by[_mes(now - timedelta(days=62))]["contratados"] == 1 and by[_mes(now - timedelta(days=62))]["honorarios"] == 500
        assert d["total_novos"] == 3 and d["total_contratados"] == 2 and d["conversao"] == 67, d
        assert d["honorarios_periodo"] == 2500
        assert d["honorarios_em_andamento"] == 5000  # B (documentacao) + D (analise); C concluido fora
        assert d["termos"]["valor"] == "Honorários"

    def test_painel_6_12_meses(self, E, dados):
        d6 = requests.get(f"{API}/office/crm/painel?meses=6", headers=_h(E["tok"]), timeout=30).json()
        assert len(d6["meses"]) == 6 and d6["total_novos"] == 4 and d6["total_contratados"] == 3 and d6["honorarios_periodo"] == 5500 and d6["conversao"] == 75
        d12 = requests.get(f"{API}/office/crm/painel?meses=12", headers=_h(E["tok"]), timeout=30).json()
        assert len(d12["meses"]) == 12 and d12["total_novos"] == 4  # E (14 meses) fora
        meses = [m["mes"] for m in d12["meses"]]
        assert meses == sorted(meses) and len(set(meses)) == 12

    def test_painel_limites_meses(self, E, dados):
        assert len(requests.get(f"{API}/office/crm/painel?meses=1", headers=_h(E["tok"]), timeout=30).json()["meses"]) == 3
        assert len(requests.get(f"{API}/office/crm/painel?meses=99", headers=_h(E["tok"]), timeout=30).json()["meses"]) == 12
        assert requests.get(f"{API}/office/crm/painel?meses=abc", headers=_h(E["tok"]), timeout=30).status_code == 422

    def test_etapas_e_responsavel(self, E, dados):
        d = requests.get(f"{API}/office/crm/painel", headers=_h(E["tok"]), timeout=30).json()
        cnt = {e["key"]: e["count"] for e in d["etapas"]}
        assert cnt["triagem"] == 1 and cnt["documentacao"] == 1 and cnt["concluido"] == 1 and cnt["analise"] == 1 and cnt["proposta"] == 1
        assert sum(cnt.values()) == 5
        assert {e["funil"] for e in d["etapas"]} == {"Captação", "Trabalho", "Pós-atendimento"}
        pr = {r["nome"]: r for r in d["por_responsavel"]}
        print(d["por_responsavel"])
        assert pr["TEST_Membro Painel"]["contratados"] == 1 and pr["TEST_Membro Painel"]["honorarios"] == 3000
        assert sum(r["contratados"] for r in d["por_responsavel"]) == 3
        assert d["por_responsavel"][0]["honorarios"] >= d["por_responsavel"][-1]["honorarios"]

    def test_patch_etapa_marca_contratado(self, E, dados):
        h = _h(E["tok"])
        before = requests.get(f"{API}/office/crm/painel?meses=3", headers=h, timeout=30).json()
        p = requests.patch(f"{API}/office/crm/clientes/{dados['ids']['a']}", headers=h, json={"etapa": "documentacao"}, timeout=30)
        assert p.status_code == 200, p.text
        after = requests.get(f"{API}/office/crm/painel?meses=3", headers=h, timeout=30).json()
        assert after["total_contratados"] == before["total_contratados"] + 1
        assert after["honorarios_em_andamento"] == before["honorarios_em_andamento"] + 1000

    def test_painel_contabil_termos(self, C):
        d = requests.get(f"{API}/office/crm/painel", headers=_h(C["tok"]), timeout=30)
        assert d.status_code == 200, d.text
        j = d.json()
        assert j["termos"]["valor"] == "Mensalidade" and j["total_novos"] == 0 and j["conversao"] == 0
        assert {e["funil"] for e in j["etapas"]} == {"Prospecção", "Carteira", "Relacionamento"}


class TestTravaRenovacao:
    # iter244 fix: trava crm_renovando é liberada mesmo quando a renovação falha (saldo insuficiente)
    def test_trava_liberada_apos_falha(self, EMP):
        oid, h = EMP["oid"], _h(EMP["tok"])
        db.credit_grants.update_one({"grant_id": EMP["gid"]}, {"$set": {"quantidade": 1}})
        db.offices.update_one({"office_id": oid}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) - timedelta(hours=1), "crm_renovar": True}})
        r1 = requests.get(f"{API}/office/crm/respostas", headers=h, timeout=30)
        assert r1.status_code == 402, r1.text
        assert "crm_renovando" not in db.offices.find_one({"office_id": oid}, {"crm_renovando": 1})
        db.credit_grants.update_one({"grant_id": EMP["gid"]}, {"$set": {"quantidade": 10}})
        r2 = requests.get(f"{API}/office/crm/respostas", headers=h, timeout=30)
        assert r2.status_code == 200, r2.text
