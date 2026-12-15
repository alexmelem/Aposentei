"""Iter288: conciliação bancária (OFX/CSV), envio automático ao contador, custos fixos no admin e franquia do contábil."""
import datetime as dt
import math
import os
import sys
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

HOJE = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
D = lambda n: (HOJE - dt.timedelta(days=n)).isoformat()
C = {}
COLS = ("gestao_lanc", "gestao_extrato", "gestao_envios")


def H(k, json_=True):
    h = {"Authorization": f"Bearer {C[k]['tok']}"}
    if json_:
        h["Content-Type"] = "application/json"
    return h


def lanc(k, tipo, valor, desc, venc, pago=False):
    r = requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": tipo, "valor": valor, "descricao": desc, "vencimento": venc, "pago": pago}, headers=H(k), timeout=30)
    r.raise_for_status()
    return r.json()["lanc_id"]


def up(k, nome, body: bytes):
    return requests.post(f"{API}/office/gestao/extrato", files={"file": (nome, body, "application/octet-stream")}, headers=H(k, False), timeout=60)


def L(k, lid):
    return seed.db.gestao_lanc.find_one({"office_id": C[k]["oid"], "lanc_id": lid}, {"_id": 0})


def ofx(movs):
    t = "OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>\n"
    for d, v, fid, memo in movs:
        t += f"<STMTTRN>\n<TRNTYPE>OTHER\n<DTPOSTED>{d.replace('-', '')}120000[-3:BRT]\n<TRNAMT>{v}\n<FITID>{fid}\n<MEMO>{memo}\n</STMTTRN>\n"
    return (t + "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>").encode()


@pytest.fixture(scope="module", autouse=True)
def setup():
    for kind in ("empresa", "escritorio"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter288 {kind}")
        h = {"Authorization": f"Bearer {tok}"}
        r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter288 {kind}", "kind": kind}, headers=h, timeout=30)
        r.raise_for_status()
        C[kind] = {"uid": uid, "tok": tok, "oid": r.json()["office_id"]}
        for p, j in (("me/private-ack", {}), ("me/perfil-inicial", {"perfil": kind}), ("me/consentimento-ia", {"aceito": True})):
            requests.post(f"{API}/{p}", json=j, headers=h, timeout=30)
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    C["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}", "Content-Type": "application/json"}
    C["custos_antes"] = (seed.db.app_settings.find_one({"key": "custos_fixos"}, {"_id": 0}) or {}).get("itens") or {}
    yield
    # restaura custos fixos como estavam
    itens = [{"chave": k, "valor": float(v["valor"]), "confirmado": v["confirmado"]} for k, v in C["custos_antes"].items()]
    requests.put(f"{API}/admin/custos-fixos", json={"itens": itens}, headers=C["adm"], timeout=30)
    for kind in ("empresa", "escritorio"):
        for c in COLS:
            seed.db[c].delete_many({"office_id": C[kind]["oid"]})
        seed.apagar(C[kind]["uid"], [C[kind]["oid"]])


# ---- Conciliação OFX: concilia, dúvida, sem par, isolamento, reimportação
class TestOFX:
    def test_import_ofx(self):
        C["a"] = lanc("empresa", "pagar", 250.0, "TEST_ Fornecedor A", D(2))
        C["b1"] = lanc("empresa", "receber", 800.0, "TEST_ Cliente B1", D(1))
        C["b2"] = lanc("empresa", "receber", 800.0, "TEST_ Cliente B2", D(3))
        C["o"] = lanc("escritorio", "pagar", 333.33, "TEST_ Conta outro espaço", D(1))
        C["fx"] = uuid.uuid4().hex[:8]
        body = ofx([(D(0), "-250.00", f"F1{C['fx']}", "PAG FORNECEDOR"), (D(0), "800.00", f"F2{C['fx']}", "PIX RECEBIDO"),
                    (D(0), "999.99", f"F3{C['fx']}", "TED SEM CONTA"), (D(0), "-333.33", f"F4{C['fx']}", "CONTA DO OUTRO")])
        C["ofx"] = body
        r = up("empresa", "extrato.ofx", body)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["lidos"] == 4 and j["repetidos"] == 0
        assert [m["lanc_id"] for m in j["conciliados"]] == [C["a"]]
        assert len(j["duvidas"]) == 1 and {c["lanc_id"] for c in j["duvidas"][0]["candidatos"]} == {C["b1"], C["b2"]}
        assert len(j["sem_par"]) == 2  # 999.99 e 333.33 (conta de outro espaço não conta)
        C["duv"] = j["duvidas"][0]["chave"]
        C["sem"] = next(m["chave"] for m in j["sem_par"] if m["valor"] == 999.99)
        C["sem333"] = next(m["chave"] for m in j["sem_par"] if m["valor"] == -333.33)

    def test_pago_em_data_extrato(self):
        a = L("empresa", C["a"])
        assert a["pago_em"] == D(0) and a.get("conciliado")
        assert L("empresa", C["b1"])["pago_em"] is None and L("empresa", C["b2"])["pago_em"] is None

    def test_isolamento(self):
        assert L("escritorio", C["o"])["pago_em"] is None
        r = requests.get(f"{API}/office/gestao/extrato", headers=H("escritorio"), timeout=30)
        assert r.status_code == 200 and r.json()["pendentes"] == []
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": C["duv"], "lanc_id": C["b1"]}, headers=H("escritorio"), timeout=30)
        assert r.status_code == 404

    def test_reimportar_repetidos(self):
        j = up("empresa", "extrato.ofx", C["ofx"]).json()
        assert j["lidos"] == 4 and j["repetidos"] == 4 and not j["conciliados"] and not j["duvidas"] and not j["sem_par"]

    def test_pendentes(self):
        p = requests.get(f"{API}/office/gestao/extrato", headers=H("empresa"), timeout=30).json()["pendentes"]
        st = {m["chave"]: m["status"] for m in p}
        assert st.get(C["duv"]) == "duvida" and st.get(C["sem"]) == "sem_par"
        assert all("_id" not in m for m in p)


# ---- Resolver: escolher conta, lançar já pago, ignorar, 409, 404
class TestResolver:
    def test_escolher(self):
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": C["duv"], "lanc_id": C["b2"]}, headers=H("empresa"), timeout=30)
        assert r.status_code == 200 and r.json()["lanc_id"] == C["b2"], r.text
        assert L("empresa", C["b2"])["pago_em"] == D(0) and L("empresa", C["b1"])["pago_em"] is None
        p = requests.get(f"{API}/office/gestao/extrato", headers=H("empresa"), timeout=30).json()["pendentes"]
        assert C["duv"] not in {m["chave"] for m in p}

    def test_resolver_de_novo_404(self):
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": C["duv"], "lanc_id": C["b1"]}, headers=H("empresa"), timeout=30)
        assert r.status_code == 404

    def test_lancar_ja_pago(self):
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": C["sem"]}, headers=H("empresa"), timeout=30)
        assert r.status_code == 200, r.text
        x = L("empresa", r.json()["lanc_id"])
        assert x["tipo"] == "receber" and x["valor"] == 999.99 and x["pago_em"] == D(0) and x.get("origem") == "extrato"
        fin = requests.get(f"{API}/office/gestao/financeiro", headers=H("empresa"), timeout=30).json()
        assert any(l["lanc_id"] == x["lanc_id"] and l["situacao"] == "pago" for l in fin["lancamentos"])

    def test_ignorar(self):
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": C["sem333"], "ignorar": True}, headers=H("empresa"), timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "ignorado"
        p = requests.get(f"{API}/office/gestao/extrato", headers=H("empresa"), timeout=30).json()["pendentes"]
        assert C["sem333"] not in {m["chave"] for m in p}

    def test_conta_ja_paga_409(self):
        c1 = lanc("empresa", "pagar", 77.77, "TEST_ Dup 1", D(1))
        lanc("empresa", "pagar", 77.77, "TEST_ Dup 2", D(2))
        j = up("empresa", "x.ofx", ofx([(D(0), "-77.77", f"F9{C['fx']}", "DUP")])).json()
        ch = j["duvidas"][0]["chave"]
        assert requests.patch(f"{API}/office/gestao/lancamentos/{c1}", json={"pago": True}, headers=H("empresa"), timeout=30).status_code == 200
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": ch, "lanc_id": c1}, headers=H("empresa"), timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EX-03", r.text

    def test_chave_inexistente_404(self):
        r = requests.post(f"{API}/office/gestao/extrato/resolver", json={"chave": "naoexiste123456"}, headers=H("empresa"), timeout=30)
        assert r.status_code == 404


# ---- CSV cp1252 e arquivo vazio
class TestCSV:
    def test_csv_cp1252(self):
        lid = lanc("empresa", "pagar", 1234.56, "TEST_ Conta de Água", D(5))
        body = f"Data;Histórico;Valor\n{HOJE.strftime('%d/%m/%Y')};Pagamento Água;-1.234,56\n{HOJE.strftime('%d/%m/%Y')};SALDO DO DIA;5.000,00\n".encode("cp1252")
        r = up("empresa", "extrato.csv", body)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["lidos"] == 1 and [m["lanc_id"] for m in j["conciliados"]] == [lid]
        assert j["conciliados"][0]["descricao"] == "Pagamento Água"
        assert L("empresa", lid)["pago_em"] == D(0)

    def test_csv_duas_linhas_iguais_mesmo_dia(self):
        # dois pagamentos idênticos legítimos no mesmo dia (sem FITID no CSV)
        body = f"Data;Histórico;Valor\n{D(1)};TEST_ PIX padaria;-12,50\n{D(1)};TEST_ PIX padaria;-12,50\n".encode()
        j = up("empresa", "dup.csv", body).json()
        assert j["lidos"] == 2
        assert len(j["sem_par"]) == 2, f"segundo movimento idêntico tratado como repetido: {j}"

    def test_vazio_422(self):
        r = up("empresa", "vazio.csv", b"Data;Historico;Valor\n")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "EX-02"
        r = up("empresa", "lixo.ofx", b"<OFX></OFX>")
        assert r.status_code == 422


# ---- Envio automático ao contador
class TestContador:
    def cfg(self):
        return requests.get(f"{API}/office/gestao/impostos", headers=H("empresa"), timeout=30).json()["cfg"]

    def test_ligar_desligar(self):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev", "auto": True}, headers=H("empresa"), timeout=30)
        assert r.status_code == 200, r.text
        c = self.cfg()
        assert c["contador_auto"] is True and c["contador_email"] == "delivered@resend.dev"
        requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev", "auto": False}, headers=H("empresa"), timeout=30)
        assert self.cfg()["contador_auto"] is False

    def test_email_invalido_e_vazio(self):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "nao-email", "auto": True}, headers=H("empresa"), timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CX-01"
        requests.put(f"{API}/office/gestao/contador", json={"email": "", "auto": True}, headers=H("empresa"), timeout=30)
        assert self.cfg()["contador_auto"] is False

    def test_so_empresa(self):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev", "auto": True}, headers=H("escritorio"), timeout=30)
        assert r.status_code == 403


# ---- Admin: custos fixos e ponto de equilíbrio
class TestCustos:
    def test_sem_admin(self):
        assert requests.get(f"{API}/admin/custos-fixos", timeout=30).status_code == 401
        assert requests.get(f"{API}/admin/custos-fixos", headers=H("empresa"), timeout=30).status_code == 403
        assert requests.put(f"{API}/admin/custos-fixos", json={"itens": []}, headers=H("empresa"), timeout=30).status_code == 403

    def test_put_recalcula(self):
        r = requests.put(f"{API}/admin/custos-fixos", json={"itens": [{"chave": "hostinger", "valor": 45, "confirmado": True}, {"chave": "gemini", "valor": 100, "confirmado": False},
                                                                      {"chave": "TEST_xx", "valor": 10, "confirmado": True}]}, headers=C["adm"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["fixo_confirmado"] == 45.0
        assert d["clientes_para_empatar"] == math.ceil(45 / d["margem_contribuicao"])
        assert "TEST_xx" not in {i["chave"] for i in d["itens"]} and "hostinger" not in d["pendentes"] and "gemini" in d["pendentes"]
        g = requests.get(f"{API}/admin/custos-fixos", headers=C["adm"], timeout=30).json()
        h = next(i for i in g["itens"] if i["chave"] == "hostinger")
        assert h["valor"] == 45.0 and h["confirmado"] is True and g["fixo_confirmado"] == 45.0

    def test_restaurar(self):
        d = requests.put(f"{API}/admin/custos-fixos", json={"itens": []}, headers=C["adm"], timeout=30).json()
        assert d["fixo_confirmado"] == 0 and d["clientes_para_empatar"] == 0


# ---- Catálogo: franquia contábil
def test_catalogo_contabil():
    pl = requests.get(f"{API}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["planos"]
    assert [p["limite_mes"] for p in pl] == [8, 30, 60, 100]
    assert [p["franquia"]["notas"] for p in pl] == [38, 77, 137, 330]
    assert [p["franquia"]["declaracoes"] for p in pl] == [4, 9, 17, 42]
    assert [p["nome"] for p in pl] == ["Assinatura Básico", "Assinatura Intermediário", "Assinatura Pró", "Assinatura Volume"]
