"""Etapa 14: conflito de interesses e encaminhamento (RQ-076 a RQ-080, RQ-108/RQ-109 com P4 em duas camadas)."""
import io
import json
import re
import uuid
import zipfile

import requests
from pymongo import MongoClient

import sys
sys.path.insert(0, "/app/backend")
import conflito as conf  # noqa: E402

B = "http://localhost:8001/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
MOTIVO = "Analisamos o vínculo e não há atuação simultânea para as duas partes neste período."


def _setup():
    email = f"test_etapa14_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Etapa Quatorze", "phone": "11987654321", "accept_terms": True})
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    oid = requests.post(f"{B}/offices", json={"name": "TEST Conflito", "kind": "escritorio"}, headers=h).json()["office_id"]
    return email, h, oid


def _case(h, title="Caso"):
    return requests.post(f"{B}/office/cases", json={"title": title}, headers=h).json()["case_id"]


def _party(h, cid, **kw):
    return requests.post(f"{B}/office/cases/{cid}/parties", json=kw, headers=h)


def _cleanup(email, oid):
    for c in ("artifact_versions", "artifacts", "case_events", "office_cases", "office_members", "case_parties", "share_consents", "share_links", "credit_grants", "offices"):
        DB[c].delete_many({"office_id": oid})
    DB.users.delete_one({"email": email})


# ---- regra pura
def test_confirmado_por_periodo_sobreposto():
    c = conf.classificar({"raiz": "11222333", "inicio": "2020-01-01", "fim": "2022-12-31"}, [{"raiz": "11222333", "inicio": "2021-06-01", "fim": None, "case_id": "a"}])
    assert c["tipo"] == "confirmado"


def test_potencial_por_periodo_distinto():
    c = conf.classificar({"raiz": "11222333", "inicio": "2010-01-01", "fim": "2012-12-31"}, [{"raiz": "11222333", "inicio": "2020-01-01", "fim": None}])
    assert c["tipo"] == "potencial" and c["gatilhos"][0]["motivo"] == "periodo_distinto"


def test_potencial_por_periodo_desconhecido():
    c = conf.classificar({"raiz": "11222333", "inicio": None}, [{"raiz": "11222333", "inicio": "2020-01-01"}])
    assert c["tipo"] == "potencial" and c["gatilhos"][0]["motivo"] == "periodo_desconhecido"


def test_nenhum_por_raiz_diferente():
    assert conf.classificar({"raiz": "11222333", "inicio": "2020-01-01"}, [{"raiz": "99888777", "inicio": "2020-01-01"}])["tipo"] == "nenhum"


def test_potencial_por_grupo():
    c = conf.classificar({"raiz": "11222333", "grupo": "Grupo Alfa"}, [{"raiz": "99888777", "grupo": "grupo alfa "}])
    assert c["tipo"] == "potencial" and c["gatilhos"][0]["motivo"] == "mesmo_grupo"


def test_dado_ausente_nao_elimina_conflito():
    assert conf.classificar({"raiz": None, "grupo": None}, [])["tipo"] == "potencial"
    assert conf.raiz("11.222.333/0001-81") == "11222333" and conf.mascarar("11.222.333/0001-81") == "11.***.***/0001-**"


# ---- servidor
def test_bloqueio_antes_do_acesso_e_recusa_em_rota_direta():
    e, h, o = _setup()
    try:
        a, b = _case(h, "Empresa cliente"), _case(h, "Trabalhador contra a empresa")
        _party(h, a, documento="11.222.333/0001-81", papel="cliente", inicio="2019-01-01")
        r = _party(h, b, documento="11.222.333/0002-62", papel="parte_contraria", inicio="2020-01-01", fim="2023-01-01")
        assert r.json()["conflito"]["tipo"] == "confirmado"
        g = requests.get(f"{B}/office/cases/{b}/conflito", headers=h).json()
        assert not g["pode_abrir"] and "seguir" not in g["decisoes_permitidas"]
        assert requests.get(f"{B}/office/cases/{b}", headers=h).status_code == 423
        assert requests.post(f"{B}/office/cases/{b}/versions", json={"artifact_type": "calculo", "content": {}, "memory": {"x": 1}, "norm_version": "1"}, headers=h).status_code == 423
        assert requests.get(f"{B}/office/cases/{b}/export", headers=h).status_code == 423
        d = requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": MOTIVO}, headers=h)
        assert d.status_code == 409 and d.json()["detail"] == "conflito_confirmado_nao_segue"
        assert requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": "recusar", "motivo": MOTIVO}, headers=h).status_code == 200
        assert requests.get(f"{B}/office/cases/{b}", headers=h).status_code == 423  # confirmado nunca permite seguir
    finally:
        _cleanup(e, o)


def test_potencial_exige_decisao_com_motivo():
    e, h, o = _setup()
    try:
        a, b = _case(h), _case(h)
        _party(h, a, documento="22333444000155", papel="cliente")
        _party(h, b, documento="22333444000155", papel="parte_contraria")  # período desconhecido
        assert requests.get(f"{B}/office/cases/{b}", headers=h).status_code == 423
        curto = requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": "curto"}, headers=h)
        assert curto.status_code == 422
        assert requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": "seguir", "motivo": MOTIVO}, headers=h).status_code == 200
        assert requests.get(f"{B}/office/cases/{b}", headers=h).status_code == 200
    finally:
        _cleanup(e, o)


def test_registro_imutavel_encadeado_e_sem_rota_de_atualizacao():
    e, h, o = _setup()
    try:
        a, b = _case(h), _case(h)
        _party(h, a, documento="33444555000166", papel="cliente")
        _party(h, b, documento="33444555000166", papel="parte_contraria")
        for dec in ("seguir", "encaminhar"):
            assert requests.post(f"{B}/office/cases/{b}/conflito/decisao", json={"decisao": dec, "motivo": MOTIVO}, headers=h).status_code == 200
        v = requests.get(f"{B}/office/conflicts/verify", headers=h).json()
        assert v["estado"] == "integro" and v["conferidos"] == 2
        aud = requests.get(f"{B}/office/conflicts/audit", headers=h).json()["registros"]
        assert [r["seq"] for r in aud] == [1, 2] and aud[1]["prev_hash"] == aud[0]["hash"]
        DB.conflict_log.update_one({"office_id": o, "seq": 1}, {"$set": {"motivo": MOTIVO + " (alterado direto no banco)"}})
        assert requests.get(f"{B}/office/conflicts/verify", headers=h).json()["estado"] == "adulterado"
        # validação de esquema recusa registro sem hash e motivo curto
        try:
            DB.conflict_log.insert_one({"office_id": o, "record_id": "x", "seq": 99, "case_id": b, "autor": "u", "at": "t", "tipo": "potencial", "decisao": "seguir", "motivo": "curto"})
            assert False
        except Exception as ex:
            assert "validation" in str(ex).lower()
        src = open("/app/backend/server.py").read()
        assert not re.search(r"conflict_log\.(update|replace|delete|find_one_and_update|find_one_and_replace|find_one_and_delete)", src)
        assert not re.search(r'@api\.(put|patch|delete)\("/office/[^"]*conflit', src)
    finally:
        DB.conflict_log.delete_many({"office_id": o})
        DB.case_heads.delete_one({"_id": f"conf:{o}"})
        _cleanup(e, o)


def test_pacote_sem_consentimento_recusado_e_hash_divergente_interrompe():
    e, h, o = _setup()
    try:
        c = _case(h, "Caso para encaminhar")
        requests.post(f"{B}/office/cases/{c}/versions", json={"artifact_type": "calculo", "content": {"rmi": "1500"}, "memory": {"regra": "media"}, "norm_version": "2026-12"}, headers=h)
        assert requests.post(f"{B}/office/cases/{c}/package", json={"consent_id": "sc_inexistente"}, headers=h).status_code == 400
        assert requests.post(f"{B}/office/cases/{c}/consent", json={"titular_nome": "Maria Teste", "destinatario": "Escritório B", "finalidade": "continuidade do caso", "aceite": False}, headers=h).status_code == 400
        cs = requests.post(f"{B}/office/cases/{c}/consent", json={"titular_nome": "Maria Teste", "destinatario": "Escritório B", "finalidade": "continuidade do caso", "aceite": True}, headers=h).json()
        pk = requests.post(f"{B}/office/cases/{c}/package", json={"consent_id": cs["consent_id"]}, headers=h)
        assert pk.status_code == 200, pk.text
        tok = pk.json()["token"]
        z1 = requests.get(f"{B}/share/{tok}")
        assert z1.status_code == 200 and requests.get(f"{B}/share/{tok}").status_code == 404  # uso único
        data = z1.content
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        assert {"manifesto.json", "LEIA-ME.txt", "documentos/consentimento.json"} <= set(names)
        # importação válida cria versão nova com origem
        imp = requests.post(f"{B}/office/import", files={"file": ("p.zip", data, "application/zip")}, headers=h)
        assert imp.status_code == 200, imp.text
        nv = imp.json()["versoes"][0]
        assert nv["version"] == 1 and nv["origem"] and imp.json()["case_id"] != c
        # hash divergente
        src = zipfile.ZipFile(io.BytesIO(data))
        art = next(n for n in names if n.startswith("artefatos/"))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for n in names:
                z.writestr(n, src.read(n) if n != art else src.read(n).replace(b"1500", b"9999"))
        bad = requests.post(f"{B}/office/import", files={"file": ("p.zip", buf.getvalue(), "application/zip")}, headers=h)
        assert bad.status_code == 422 and bad.json()["detail"] == {"hash_divergente": art}
        # pacote sem consentimento
        buf2 = io.BytesIO()
        with zipfile.ZipFile(buf2, "w") as z:
            for n in names:
                if n != "documentos/consentimento.json":
                    z.writestr(n, src.read(n))
        sem = requests.post(f"{B}/office/import", files={"file": ("p.zip", buf2.getvalue(), "application/zip")}, headers=h)
        assert sem.status_code == 422 and sem.json()["detail"] == "pacote_sem_consentimento"
    finally:
        _cleanup(e, o)


def test_pacote_forjado_com_hashes_recalculados_recusado():
    import hashlib
    e, h, o = _setup()
    try:
        c = _case(h, "Caso forjado")
        requests.post(f"{B}/office/cases/{c}/versions", json={"artifact_type": "calculo", "content": {"rmi": "1500"}, "memory": {"regra": "media"}, "norm_version": "2026-12"}, headers=h)
        cs = requests.post(f"{B}/office/cases/{c}/consent", json={"titular_nome": "Maria Teste", "destinatario": "Escritório B", "finalidade": "continuidade do caso", "aceite": True}, headers=h).json()
        tok = requests.post(f"{B}/office/cases/{c}/package", json={"consent_id": cs["consent_id"]}, headers=h).json()["token"]
        src = zipfile.ZipFile(io.BytesIO(requests.get(f"{B}/share/{tok}").content))
        files = {n: src.read(n) for n in src.namelist() if n != "manifesto.json"}
        art = next(n for n in files if n.startswith("artefatos/"))
        files[art] = files[art].replace(b"1500", b"9999")
        man = json.loads(src.read("manifesto.json"))
        man["arquivos"] = [{"nome": n, "sha256": hashlib.sha256(files[n]).hexdigest()} for n in sorted(files) if n.startswith(("artefatos/", "memoria/", "documentos/"))]
        man["sha256_conjunto"] = hashlib.sha256(json.dumps(man["arquivos"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for n, b in files.items():
                z.writestr(n, b)
            z.writestr("manifesto.json", json.dumps(man))
        r = requests.post(f"{B}/office/import", files={"file": ("p.zip", buf.getvalue(), "application/zip")}, headers=h)
        assert r.status_code == 422
        bad = io.BytesIO()
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("manifesto.json", json.dumps({"consent_id": "x", "arquivos": [{"x": 1}]}))
            z.writestr("documentos/consentimento.json", "{}")
        assert requests.post(f"{B}/office/import", files={"file": ("p.zip", bad.getvalue(), "application/zip")}, headers=h).status_code == 422
    finally:
        _cleanup(e, o)
