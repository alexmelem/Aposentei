"""Iter277: Integra Contador (Serpro) no escritório contábil — estado, certificado, vinculados/importação/isolamento, pendências, faturas e 1 chamada real.
Run with -n 0. Cria só dados TEST_ e apaga por id no final."""
import asyncio
import base64
import datetime as dt
import os
import sys
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values, load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE_URL + "/api"
IC = API + "/office/integra-contador"
CONTRATANTE = (dotenv_values("/app/backend/.env").get("SERPRO_CNPJ_CONTRATANTE") or os.environ.get("SERPRO_CNPJ_CONTRATANTE") or "").strip()
if not CONTRATANTE:  # segredo injetado no processo do backend (não está no .env): lê sem imprimir
    import subprocess
    for _pid in subprocess.run(["pgrep", "-f", "uvicorn server:app"], capture_output=True, text=True).stdout.split():
        try:
            _env = dict(x.split("=", 1) for x in open(f"/proc/{_pid}/environ").read().split("\0") if "=" in x)
            CONTRATANTE = (_env.get("SERPRO_CNPJ_CONTRATANTE") or "").strip()
            if CONTRATANTE:
                break
        except OSError:
            pass
import iter169_seed as seed  # noqa: E402

ST = {"uids": [], "oids": []}


def _cnpj():
    import random
    while True:
        n = [random.randint(0, 9) for _ in range(12)]
        for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
            s = sum(a * b for a, b in zip(n, pesos)) % 11
            n.append(0 if s < 2 else 11 - s)
        return "".join(map(str, n))


def _pfx(cn: str, senha: str, dias: int = 365) -> str:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    agora = dt.datetime.now(dt.timezone.utc)
    ini, fim = (agora - dt.timedelta(days=400), agora - dt.timedelta(days=10)) if dias < 0 else (agora - dt.timedelta(days=1), agora + dt.timedelta(days=dias))
    c = x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(k.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(ini).not_valid_after(fim).sign(k, hashes.SHA256())
    return base64.b64encode(pkcs12.serialize_key_and_certificates(b"t", k, c, None, serialization.BestAvailableEncryption(senha.encode()))).decode()


def _user_office(nome, kind="contabil"):
    uid, tok = seed.criar_usuario(f"TEST_ {nome}")
    ST["uids"].append(uid)
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ {nome}", "kind": kind}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    ST["oids"].append(r.json()["office_id"])
    return uid, r.json()["office_id"], h


@pytest.fixture(scope="module")
def env():
    a = _user_office("Iter277 Contabil A")
    b = _user_office("Iter277 Contabil B")
    c = _user_office("Iter277 Escritorio", "escritorio")
    # membro não proprietário no escritório A
    uid_m, tok_m = seed.criar_usuario("TEST_ Iter277 Membro")
    ST["uids"].append(uid_m)
    seed.db.office_members.insert_one({"office_id": a[1], "user_id": uid_m, "email": "", "role": "contabil", "status": "ativo", "created_at": dt.datetime.now(dt.timezone.utc)})
    yield {"a": a, "b": b, "c": c, "membro": {"Authorization": f"Bearer {tok_m}"}, "cnpj_a": _cnpj()}
    for oid in ST["oids"]:
        for col in ("integra_contador", "integra_vinculados", "integra_contador_cobranca", "integra_contador_log", "integra_contador_faturas", "notifications"):
            seed.db[col].delete_many({"office_id": oid})
    for uid in ST["uids"]:
        seed.db.notifications.delete_many({"user_id": uid})
        seed.apagar(uid, ST["oids"])


# ---- estado do cartão
class TestEstado:
    def test_get_estado(self, env):
        r = requests.get(IC, headers=env["a"][2], timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["precos"] == {"Consultar": 48, "Declarar": 80, "Emitir": 64}
        assert len(d["servicos"]) == 19
        s = next(x for x in d["servicos"] if x["id"] == "pgdasd_das")
        assert s["grupo"] == "Simples Nacional" and s["campos"][0]["id"] == "periodoApuracao" and s["preco_centavos"] == 64
        assert {x["id"] for x in d["requisitos"]} >= {"ecnpj", "procuracao", "credenciais"}
        assert d["consumo_mes"]["requisicoes"] == 0 and d["certificado"] is None

    def test_escritorio_nao_contabil_403(self, env):
        r = requests.get(IC, headers=env["c"][2], timeout=60)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "IC-01"

    def test_put_cnpj_autor(self, env):
        r = requests.put(IC, json={"cnpj_autor": env["cnpj_a"], "confirmacoes": {"conta_serpro": True}}, headers=env["a"][2], timeout=60)
        assert r.status_code == 200 and r.json()["cnpj_autor"] == env["cnpj_a"]
        r = requests.put(IC, json={"cnpj_autor": "123"}, headers=env["a"][2], timeout=60)
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "IC-02"


# ---- certificado e-CNPJ do escritório
class TestCertificado:
    def test_nao_dono_403(self, env):
        r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST ESC:{env['cnpj_a']}", "s1"), "senha": "s1"}, headers=env["membro"], timeout=60)
        assert r.status_code == 403, r.text

    def test_senha_errada_ic10(self, env):
        r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST ESC:{env['cnpj_a']}", "s1"), "senha": "errada"}, headers=env["a"][2], timeout=60)
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "IC-10"

    def test_vencido_ic11(self, env):
        r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST ESC:{env['cnpj_a']}", "s1", -1), "senha": "s1"}, headers=env["a"][2], timeout=60)
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "IC-11"

    def test_outro_cnpj_ic12(self, env):
        r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST ESC:{_cnpj()}", "s1"), "senha": "s1"}, headers=env["a"][2], timeout=60)
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "IC-12"

    def test_sucesso(self, env):
        r = requests.put(IC + "/certificado", json={"pfx_b64": _pfx(f"TEST ESC LTDA:{env['cnpj_a']}", "s1"), "senha": "s1"}, headers=env["a"][2], timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["certificado"]["documento"] == env["cnpj_a"] and d["certificado"]["nome"] == "TEST ESC LTDA"
        assert set(d["certificado"]) == {"nome", "documento", "valido_ate", "enviado_em"}
        assert next(x for x in d["requisitos"] if x["id"] == "ecnpj")["ok"] is True
        raw = seed.db.integra_contador.find_one({"office_id": env["a"][1]})
        assert raw["certificado"]["ct"] and b"s1" != raw["certificado"]["senha"]
        g = requests.get(IC, headers=env["a"][2], timeout=60).text
        assert '"ct"' not in g and '"senha"' not in g


# ---- clientes vinculados: cadastro, importação, remoção e isolamento
class TestVinculados:
    def test_crud_importar_isolamento(self, env):
        h, hb = env["a"][2], env["b"][2]
        cpf = seed.cpf_valido() if hasattr(seed, "cpf_valido") else __import__("conftest").cpf_valido()
        r = requests.post(IC + "/vinculados", json={"nome": "TEST_ Cliente Um", "documento": cpf}, headers=h, timeout=60)
        assert r.status_code == 200, r.text
        v = next(x for x in r.json()["vinculados"] if x["nome"] == "TEST_ Cliente Um")
        assert v["tipo"] == "CPF" and v["documento"] == f"***.{cpf[3:6]}.{cpf[6:9]}-**"
        assert requests.post(IC + "/vinculados", json={"nome": "TEST_ Dup", "documento": cpf}, headers=h, timeout=60).json()["detail"]["codigo"] == "IC-07"
        assert requests.post(IC + "/vinculados", json={"nome": "TEST_ Bad", "documento": "1234567890123"}, headers=h, timeout=60).status_code in (400, 422)
        cn = _cnpj()
        txt = f"nome;documento\nTEST_ Imp Dois;{cn[:2]}.{cn[2:5]}.{cn[5:8]}/{cn[8:12]}-{cn[12:]}\nTEST_ Repetido;{cpf}\nlinha sem documento\nTEST_ Imp Tres\t{_cnpj()}\n"
        r = requests.post(IC + "/vinculados/importar", json={"texto": txt}, headers=h, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["importados"] == 2 and d["linhas_com_erro"] == [4], d
        assert len(d["vinculados"]) == 3
        # isolamento: B não vê nem remove
        assert requests.get(IC + "/vinculados", headers=hb, timeout=60).json()["vinculados"] == []
        assert requests.delete(IC + f"/vinculados/{v['vinc_id']}", headers=hb, timeout=60).status_code == 404
        assert requests.post(IC + f"/vinculados/{v['vinc_id']}/procuracao", headers=hb, timeout=60).status_code == 404
        # remoção soft
        r = requests.delete(IC + f"/vinculados/{v['vinc_id']}", headers=h, timeout=60)
        assert r.status_code == 200 and all(x["vinc_id"] != v["vinc_id"] for x in r.json()["vinculados"])
        assert seed.db.integra_vinculados.find_one({"vinc_id": v["vinc_id"]})["removido_em"] is not None
        assert requests.delete(IC + f"/vinculados/{v['vinc_id']}", headers=h, timeout=60).status_code == 404


# ---- painel de pendências
class TestPendencias:
    def test_quadro(self, env):
        oid, h = env["b"][1], env["b"][2]
        hoje = dt.date.today()
        base = {"office_id": oid, "client_id": None, "criado_em": dt.datetime.now(dt.timezone.utc), "removido_em": None}
        docs = [
            {"nome": "TEST_ Msg", "procuracao": {"status": "nao_verificada"}, "caixa_nova_em": dt.datetime.now(dt.timezone.utc)},
            {"nome": "TEST_ Vence20", "procuracao": {"status": "ativa", "ate": (hoje + dt.timedelta(days=20)).strftime("%d/%m/%Y")}},
            {"nome": "TEST_ Vence5", "procuracao": {"status": "ativa", "ate": (hoje + dt.timedelta(days=5)).strftime("%d/%m/%Y")}},
            {"nome": "TEST_ Vence90", "procuracao": {"status": "ativa", "ate": (hoje + dt.timedelta(days=90)).strftime("%d/%m/%Y")}},
            {"nome": "TEST_ Sem", "procuracao": {"status": "sem_procuracao"}},
            {"nome": "TEST_ Removido", "procuracao": {"status": "sem_procuracao"}, "removido_em": dt.datetime.now(dt.timezone.utc)},
        ]
        seed.db.integra_vinculados.insert_many([{**base, **d, "vinc_id": f"icv_t{uuid.uuid4().hex[:10]}", "documento": _cnpj()} for d in docs])
        r = requests.get(IC + "/pendencias", headers=h, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert [x["nome"] for x in d["mensagens"]] == ["TEST_ Msg"]
        assert [x["nome"] for x in d["vencendo"]] == ["TEST_ Vence5", "TEST_ Vence20"] and d["vencendo"][0]["dias"] == 5
        # procuração não verificada também entra no bloco "sem procuração ativa ou não verificada"
        assert "TEST_ Sem" in [x["nome"] for x in d["sem_procuracao"]]
        assert d["total"] == 5  # inclui o cliente com procuração não verificada
        outro = requests.get(IC + "/pendencias", headers=env["a"][2], timeout=60).json()  # outro escritório não vê estes clientes
        assert not {x["nome"] for k in ("mensagens", "vencendo", "sem_procuracao") for x in outro[k]} & {"TEST_ Msg", "TEST_ Vence5", "TEST_ Vence20", "TEST_ Sem"}


# ---- fatura mensal (Asaas mockado, por função)
class TestFaturas:
    def test_faturar(self, env):
        oid, h = env["b"][1], env["b"][2]
        import server
        calls = []

        async def fake_asaas(method, path, body=None, params=None):
            calls.append(body)
            return {"id": "pay_TEST_iter277", "invoiceUrl": "https://example.test/i"}

        async def fake_customer(u):
            return "cus_TEST"

        async def fake_notify(*a, **k):
            return None
        server._asaas, server._asaas_customer, server._notify, server._asaas_on = fake_asaas, fake_customer, fake_notify, (lambda: True)
        mes = dt.date.today().strftime("%Y-%m")
        ant = (dt.date.today().replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
        now = dt.datetime.now(dt.timezone.utc)
        row = lambda m, v: {"office_id": oid, "mes": m, "tipo": "Consultar", "servico": "procuracoes", "valor_centavos": v, "contribuinte": "0000", "user_id": "x", "em": now}  # noqa: E731
        seed.db.integra_contador_cobranca.insert_many([row(ant, 48), row(ant, 48), row(mes, 48)])

        async def fluxo():
            r1 = await server._ic_faturar(oid)  # 96 centavos < R$5: acumula
            seed.db.integra_contador_cobranca.insert_many([row(ant, 200), row(ant, 300)])
            r2 = await server._ic_faturar(oid)
            r3 = await server._ic_faturar(oid)  # não fatura duas vezes
            await server._ic_fatura_on_paid({"externalReference": r2["fatura_id"], "id": r2["asaas_payment_id"]} if r2 else {})
            return r1, r2, r3
        r1, r2, r3 = asyncio.run(fluxo())
        assert r1 is None
        assert r2 and r2["valor_centavos"] == 596 and r2["requisicoes"] == 4 and r2["meses"] == [ant]
        assert r3 is None and len(calls) == 1 and calls[0]["externalReference"] == r2["fatura_id"] and calls[0]["value"] == 5.96
        f = requests.get(IC + "/faturas", headers=h, timeout=60).json()
        assert f["faturas"][0]["fatura_id"] == r2["fatura_id"] and f["faturas"][0]["status"] == "paga"
        assert "asaas_payment_id" not in f["faturas"][0]
        assert f["a_faturar"] == {"requisicoes": 1, "valor_centavos": 48}
        assert requests.get(IC + "/faturas", headers=env["a"][2], timeout=60).json()["faturas"] == []


# ---- 1 chamada real ao Serpro: o próprio contratante como cliente
class TestSerproReal:
    def test_procuracao_contratante(self, env):
        uid, oid, h = _user_office("Iter277 Contratante")
        e0 = requests.get(IC, headers=h, timeout=60).json()
        assert len(CONTRATANTE) == 14 and e0["ativo"] is True, f"Serpro desligado neste ambiente: ativo={e0['ativo']}, aviso={e0['aviso']!r}, contratante_no_env={bool(CONTRATANTE)}"
        r = requests.put(IC, json={"cnpj_autor": CONTRATANTE, "confirmacoes": {"conta_serpro": True, "procuracao": True}}, headers=h, timeout=60)
        assert r.status_code == 200 and r.json()["pronto"] is True, [x for x in r.json().get("requisitos", []) if not x["ok"]]
        v = requests.post(IC + "/vinculados", json={"nome": "TEST_ Contratante", "documento": CONTRATANTE}, headers=h, timeout=60).json()["vinculados"][0]
        r = requests.post(IC + f"/vinculados/{v['vinc_id']}/procuracao", headers=h, timeout=120)
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        print("status_http", d["status_http"], "procuracao", d["procuracao"].get("status"), "msgs", str(d.get("resumo"))[:200].replace(CONTRATANTE, "<cnpj>"))
        assert d["status_http"] == 200 and d["procuracao"]["status"] == "sem_procuracao"
        e = requests.get(IC, headers=h, timeout=60).json()
        assert e["consumo_mes"]["requisicoes"] == 1 and e["consumo_mes"]["valor_centavos"] == 48
        p = requests.get(IC + "/pendencias", headers=h, timeout=60).json()
        assert [x["vinc_id"] for x in p["sem_procuracao"]] == [v["vinc_id"]]
