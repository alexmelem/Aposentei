"""TISO-01..20 (isolamento entre espaços) e TPA-04..15 (primeiro ato, registro declarado). Dados de teste com prefixo e limpeza."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import requests
from pymongo import MongoClient

_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
B = "http://localhost:8001/api"
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
U, O = [], []
CNPJ = "11222333000181"  # válido no formato


def _user():
    email = f"test_tiso_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Tiso", "phone": "11987654321", "accept_terms": True})
    assert r.status_code == 200, r.text
    U.append(email)
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _esp(h, catalogo="escritorio", nome="TEST Tiso Esc", **kw):
    r = requests.post(f"{B}/espacos", json={"catalogo": catalogo, "nome": nome, **kw}, headers=h)
    if r.status_code == 200:
        O.append(r.json()["office_id"])
    return r


def teardown_module(_m):
    for c in ("office_clients", "office_members", "office_cases", "acesso_espaco_log", "read_log"):
        DB[c].delete_many({"office_id": {"$in": O}})
    DB.offices.delete_many({"office_id": {"$in": O}})
    for e in U:
        u = DB.users.find_one({"email": e})
        if u:
            DB.registros_declarados.delete_many({"user_id": u["user_id"]})
            DB.acesso_espaco_log.delete_many({"user_id": u["user_id"]})
            DB.users.delete_one({"_id": u["_id"]})


def test_tpa04_tiso_01_03_espaco_do_cliente_ignorado():
    _, ha = _user()
    _, hb = _user()
    oa = _esp(ha, nome="TEST A").json()["office_id"]
    ob = _esp(hb, nome="TEST B").json()["office_id"]
    assert DB.office_members.find_one({"office_id": oa})["role"] == "proprietario"  # TPA-04: vínculo de administrador
    cid = requests.post(f"{B}/office/clients", json={"name": "TEST Cliente A"}, headers=ha).json()["client_id"]
    # TISO-03 cabeçalho, TISO-02 consulta, TISO-01 corpo: tudo ignorado; B continua no próprio espaço
    for kw in ({"headers": {**hb, "X-Office-Id": oa}}, {"headers": hb, "params": {"office_id": oa}}):
        r = requests.get(f"{B}/office/clients", **kw)
        assert r.status_code == 200 and r.json() == []
    r = requests.post(f"{B}/office/clients", json={"name": "TEST via corpo", "office_id": oa}, headers=hb)
    assert r.status_code == 200 and DB.office_clients.find_one({"client_id": r.json()["client_id"]})["office_id"] == ob
    assert requests.get(f"{B}/office/clients/{cid}", headers={**hb, "X-Office-Id": oa}).status_code == 404
    assert DB.acesso_espaco_log.count_documents({"office_id": ob, "ignorado": {"$ne": None}}) >= 2


def test_tiso04_papel_do_cliente_ignorado():
    ea, ha = _user()
    eb, hb = _user()
    _esp(ha, nome="TEST Papel")
    tok = requests.post(f"{B}/office/invites", json={"email": eb, "role": "apoio"}, headers=ha).json()["invite_token"]
    assert requests.post(f"{B}/convites/{tok}/aceitar", headers=hb).status_code == 200
    r = requests.post(f"{B}/office/invites", json={"email": "x_tiso@example.org", "role": "apoio"}, headers={**hb, "X-Papel": "proprietario", "X-Role": "proprietario"})
    assert r.status_code == 403 and r.json() == {"detail": "acesso_recusado"}


def test_tiso05_06_17_recusa_identica():
    _, ha = _user()
    _, hx = _user()  # sem vínculo
    _esp(ha, nome="TEST Rec")
    sem = requests.get(f"{B}/office/clients", headers=hx)
    _, hb = _user()
    _esp(hb, nome="TEST Rec2")
    eb2, hb2 = _user()
    tok = requests.post(f"{B}/office/invites", json={"email": eb2, "role": "apoio"}, headers=hb).json()["invite_token"]
    requests.post(f"{B}/convites/{tok}/aceitar", headers=hb2)
    papel = requests.post(f"{B}/office/invites", json={"email": "y_tiso@example.org", "role": "apoio"}, headers=hb2)
    assert sem.status_code == papel.status_code == 403 and sem.json() == papel.json() == {"detail": "acesso_recusado"}


def test_tiso07_08_09_18_lista_e_contagem_so_do_espaco():
    _, ha = _user()
    _, hb = _user()
    _esp(ha, nome="TEST L1"); _esp(hb, nome="TEST L2")
    for i in range(3):
        requests.post(f"{B}/office/cases", json={"title": f"TEST caso A{i}"}, headers=ha)
    cb = requests.post(f"{B}/office/cases", json={"title": "TEST caso B"}, headers=hb).json()["case_id"]
    la = requests.get(f"{B}/office/cases", headers=ha).json()
    assert len(la) == 3 and cb not in [c["case_id"] for c in la]
    assert requests.get(f"{B}/office/cases/{cb}/verify", headers=ha).status_code == 404


def test_tiso11_aplicativo_nao_opera_escritorio():
    _, h = _user()
    _esp(h, nome="TEST App")
    assert requests.get(f"{B}/office/clients", headers={**h, "X-Superficie": "app"}).json() == {"detail": "acesso_recusado"}
    assert requests.get(f"{B}/office/clients", headers={**h, "X-Superficie": "site"}).status_code == 200


def test_tiso13_vinculo_removido_na_requisicao_seguinte():
    _, ha = _user()
    eb, hb = _user()
    _esp(ha, nome="TEST Remov")
    tok = requests.post(f"{B}/office/invites", json={"email": eb, "role": "advogado"}, headers=ha).json()["invite_token"]
    requests.post(f"{B}/convites/{tok}/aceitar", headers=hb)
    assert requests.get(f"{B}/office/clients", headers=hb).status_code == 200
    requests.get(f"{B}/espacos", headers=hb)
    assert requests.post(f"{B}/office/members/{eb}/deactivate", headers=ha).status_code == 200
    r = requests.get(f"{B}/office/clients", headers=hb)
    assert r.status_code == 403 and r.json()["detail"] == "vinculo_encerrado"


def test_tiso15_16_convite_uso_unico_e_token_invalido():
    ea, ha = _user()
    eb, hb = _user()
    _esp(ha, nome="TEST Convite Secreto")
    tok = requests.post(f"{B}/office/invites", json={"email": eb, "role": "apoio"}, headers=ha).json()["invite_token"]
    v = requests.get(f"{B}/convites/{tok}").json()
    assert v["estado"] == "valido" and v["escritorio"] == "TEST Convite Secreto"
    _, hc = _user()
    r7 = requests.post(f"{B}/convites/{tok}/aceitar", headers=hc)
    assert r7.status_code == 403 and r7.json()["detail"]["codigo"] == "TR-07"
    assert requests.post(f"{B}/convites/{tok}/aceitar", headers=hb).status_code == 200
    assert requests.post(f"{B}/convites/{tok}/aceitar", headers=hb).status_code == 410
    inv = requests.get(f"{B}/convites/{tok}").json()
    assert "escritorio" not in inv and "Secreto" not in str(inv)
    assert "Secreto" not in requests.get(f"{B}/convites/xxxxxxxxxxxxxxxxxxxxxxxx").text


def test_tiso14_convite_revogado_nao_cria_vinculo():
    ea, ha = _user()
    eb, hb = _user()
    oid = _esp(ha, nome="TEST Revog").json()["office_id"]
    tok = requests.post(f"{B}/office/invites", json={"email": eb, "role": "apoio"}, headers=ha).json()["invite_token"]
    requests.post(f"{B}/office/members/{eb}/deactivate", headers=ha)
    assert requests.post(f"{B}/convites/{tok}/aceitar", headers=hb).status_code == 410
    assert not DB.office_members.find_one({"office_id": oid, "email": eb, "status": "ativo"})


def test_tpa05_tiso19_contabil_sem_declaracao():
    _, h = _user()
    antes = DB.offices.count_documents({})
    r = _esp(h, "contabil", "TEST Contábil", registro={"tipo": "CRC", "numero": "12345", "uf": "PA", "aceite": False})
    assert r.status_code == 422 and DB.offices.count_documents({}) == antes  # declaração enviada sem aceite é recusada
    r = _esp(h, "contabil", "TEST Contábil")
    assert r.status_code == 200  # CRC é declaratório e opcional (dez/2026)
    r = _esp(h, "contabil", "TEST Contábil 2", registro={"tipo": "CRC", "numero": "12345", "uf": "PA", "aceite": True})
    assert r.status_code == 200  # declarar continua possível
    reg = DB.registros_declarados.find_one({"tipo": "CRC", "numero": "12345", "ativo": True}, sort=[("aceito_em", -1)])
    assert reg["texto_aceito"].startswith("Declaro") and reg["versao_texto"] and reg["ip"] is not None


def test_tpa06_15_tiso20_empresa_cnpj():
    _, h = _user()
    assert _esp(h, "empresa", "TEST Emp sem CNPJ").status_code == 200  # CNPJ opcional e declaratório
    assert _esp(h, "empresa", "TEST Emp", cnpj="1122233300").status_code == 422  # menos de 14 números
    a = _esp(h, "empresa", "TEST Emp", cnpj=CNPJ).json()
    b = requests.post(f"{B}/espacos", json={"catalogo": "empresa", "nome": "TEST Emp 2", "cnpj": "11.222.333/0001-81"}, headers=h).json()
    assert b["office_id"] == a["office_id"] and b.get("existente") is True


def test_tpa07_08_09_11_12_13_travas_de_servico():
    _, h = _user()
    _esp(h, nome="TEST Trava")
    g = lambda slug: requests.get(f"{B}/espaco/servico/{slug}", headers=h).json()  # noqa: E731
    assert g("leitura-cnis")["pode"] is True
    assert g("peca-judicial-recurso")["pode"] is True  # registro é declaratório e opcional (dez/2026): não trava
    assert g("relatorio-caso")["codigo"] == "TR-02"  # TPA-09
    assert g("conferencia-retencao")["codigo"] == "TR-01" and g("conferencia-retencao")["espaco_correto"] == "contabil"  # TPA-08
    requests.post(f"{B}/registro", json={"tipo": "OAB", "numero": "12345", "uf": "PA", "aceite": True}, headers=h)
    assert g("peca-judicial-recurso")["pode"] is True
    me = requests.get(f"{B}/auth/me", headers=h).json()["user_id"]
    rid = DB.registros_declarados.find_one({"user_id": me, "tipo": "OAB", "ativo": True})["reg_id"]
    DB.registros_declarados.update_one({"reg_id": rid}, {"$set": {"estado": "em_contestacao"}})
    assert g("peca-judicial-recurso")["pode"] is True  # contestação não trava
    DB.registros_declarados.update_one({"reg_id": rid}, {"$set": {"estado": "declarado", "reconfirmar_em": datetime.now(timezone.utc) - timedelta(days=31)}})
    assert g("acao-justica")["pode"] is True  # vencido não trava
    _, h2 = _user()
    _esp(h2, "contabil", "TEST C2", registro={"tipo": "CRC", "numero": "54321", "uf": "SP", "aceite": True})
    r = requests.get(f"{B}/espaco/servico/revisao-beneficio-trabalhador", headers=h2).json()
    assert r["codigo"] == "TR-01" and r["texto"].startswith("Este serviço roda no espaço de casos de clientes")  # TPA-07


def test_tpa14_sem_palavra_verificado():
    assert DB.registros_declarados.count_documents({"$or": [{"estado": {"$regex": "verificad", "$options": "i"}}, {"texto_aceito": {"$regex": "verificad", "$options": "i"}}]}) == 0
    src = open("/app/backend/espacos.py", encoding="utf-8").read().lower()
    assert "verificado" not in src


def test_tpa03_seletor_dois_espacos():
    _, h = _user()
    a = _esp(h, nome="TEST S1").json()["office_id"]
    b = _esp(h, nome="TEST S2").json()["office_id"]
    l = requests.get(f"{B}/espacos", headers=h).json()["espacos"]
    assert len(l) == 2 and sum(e["atual"] for e in l) == 1 and next(e for e in l if e["atual"])["office_id"] == b
    assert requests.post(f"{B}/espacos/ativo", json={"office_id": a}, headers=h).status_code == 200
    assert requests.get(f"{B}/office/members", headers=h).json()["office"]["name"] == "TEST S1"
    _, hx = _user()
    assert requests.post(f"{B}/espacos/ativo", json={"office_id": a}, headers=hx).json() == {"detail": "acesso_recusado"}
