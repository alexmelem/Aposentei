"""Etapa 2 (RQ-006 a RQ-014): caso como unidade, versão imutável com hash de conteúdo + memória, eventos encadeados,
numeração atômica sob concorrência e conferência de manifesto."""
import concurrent.futures as cf
import uuid

import requests
from pymongo import MongoClient

B = "http://localhost:8001/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]


def _setup():
    email = f"test_etapa2_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Etapa Dois", "phone": "11987654321", "accept_terms": True})
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    oid = requests.post(f"{B}/offices", json={"name": "TEST Acervo", "kind": "escritorio"}, headers=h).json()["office_id"]
    cid = requests.post(f"{B}/office/cases", json={"title": "Caso teste"}, headers=h).json()["case_id"]
    return email, h, oid, cid


def _cleanup(email, oid, cid):
    for c in ("artifact_versions", "artifacts", "integrity_checks", "case_events", "office_cases", "office_members", "read_log", "offices"):
        DB[c].delete_many({"office_id": oid})
    DB.counters.delete_many({"_id": {"$regex": f"^(v|ev):{cid}"}})
    DB.users.delete_one({"email": email})


def _ver(h, cid, **kw):
    body = {"artifact_type": "calculo", "content": {"rmi": "1518.00"}, "memory": {"entradas": [1], "regra": "media"}, "norm_version": "2026-12", **kw}
    return requests.post(f"{B}/office/cases/{cid}/versions", json=body, headers=h)


def test_rq006_versao_sem_memoria_recusada():
    e, h, o, c = _setup()
    try:
        assert _ver(h, c, memory=None).status_code == 422
        assert _ver(h, c, artifact_type="analise_cnis").status_code == 422
    finally:
        _cleanup(e, o, c)


def test_rq007_sem_rota_de_edicao():
    e, h, o, c = _setup()
    try:
        vid = _ver(h, c).json()["version_id"]
        for m in (requests.put, requests.patch):
            assert m(f"{B}/office/cases/{c}/versions/{vid}", json={"content": {}}, headers=h).status_code in (404, 405)
    finally:
        _cleanup(e, o, c)


def test_rq008_adulteracao_de_conteudo_e_memoria_reprovada():
    e, h, o, c = _setup()
    try:
        _ver(h, c)
        _ver(h, c, content={"rmi": "2000.00"})
        assert requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()["ok"] is True
        DB.artifact_versions.update_one({"case_id": c, "version": 1}, {"$set": {"content.rmi": "9999.00"}})
        r = requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()
        assert r["ok"] is False and "versao:calculo:1" in r["falhas"]
        DB.artifact_versions.update_one({"case_id": c, "version": 1}, {"$set": {"content.rmi": "1518.00"}})
        DB.artifact_versions.update_one({"case_id": c, "version": 2}, {"$set": {"memory.regra": "outra"}})
        assert "versao:calculo:2" in requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()["falhas"]
        assert requests.get(f"{B}/office/cases/{c}/export", headers=h).status_code == 409
    finally:
        _cleanup(e, o, c)


def test_rq009_cadeia_de_eventos():
    e, h, o, c = _setup()
    try:
        _ver(h, c)
        evs = requests.get(f"{B}/office/cases/{c}", headers=h).json()["events"]
        assert [x["seq"] for x in evs] == [1, 2] and evs[1]["prev_hash"] == evs[0]["hash"]
        DB.case_events.delete_one({"case_id": c, "seq": 1})
        assert requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()["ok"] is False
    finally:
        _cleanup(e, o, c)


def test_rq010_concorrencia_sem_numero_repetido():
    e, h, o, c = _setup()
    try:
        with cf.ThreadPoolExecutor(10) as ex:
            res = list(ex.map(lambda i: _ver(h, c, content={"i": i}).json()["version"], range(20)))
        assert sorted(res) == list(range(1, 21))
    finally:
        _cleanup(e, o, c)


def test_rq011_manifesto_confere_e_reprova_alterado():
    e, h, o, c = _setup()
    try:
        _ver(h, c)
        _ver(h, c, artifact_type="documento_cliente", memory=None, content={"t": "x"})
        exp = requests.get(f"{B}/office/cases/{c}/export", headers=h).json()
        assert len(exp["manifesto"]["arquivos"]) == 2
        assert requests.post(f"{B}/office/manifest/check", json=exp, headers=h).json()["ok"] is True
        exp["versoes"][0]["content"] = {"rmi": "1.00"}
        assert requests.post(f"{B}/office/manifest/check", json=exp, headers=h).json()["ok"] is False
    finally:
        _cleanup(e, o, c)


def test_rq012_caso_de_outro_escritorio():
    e, h, o, c = _setup()
    e2, h2, o2, c2 = _setup()
    try:
        assert requests.get(f"{B}/office/cases/{c}", headers=h2).status_code == 404
        assert _ver(h2, c).status_code == 404
    finally:
        _cleanup(e, o, c)
        _cleanup(e2, o2, c2)
