"""Iter151: teto do INSS em cada salário (correcao.media_corrigida + /simulacao/consumidor/documentos) e carta à empresa assinada (gov.br).
Rode: pytest tests/test_iter151_teto_carta_assinada.py -v -n 0 (IA real na leitura do CNIS)."""
import io
import sys
import uuid
from datetime import date, datetime, timezone

import pytest
import requests

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401,E402
from test_iter146_cobranca_simulador_vinculos_pericia import BASE, DB  # noqa: E402
from test_iter150_ofertas_ppp_media_vinculos import pdf  # noqa: E402
import correcao  # noqa: E402

SUF = uuid.uuid4().hex[:6]
C = {"users": [], "pedidos": [], "docs": [], "ppp": []}
E = {}
CONF = {"periodos": [{"itens": [{"tipo": "alerta", "texto": "TEST EPI sem CA informado."}]}], "gerais": ["TEST Falta responsável técnico."], "precedentes": [],
        "dados": {"empresa": "TEST EMPRESA X"}}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it151_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It151 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}, j["session_token"]


def assinado_pyhanko(data: bytes) -> bytes:
    """Assina o PDF com certificado autoassinado (pyhanko)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from datetime import timedelta
    from pyhanko.sign import signers
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.keys import load_cert_from_pemder, load_private_key_from_pemder  # noqa: F401
    import tempfile
    import os
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "TEST Assinante")])
    now = datetime.now(timezone.utc)
    cert = x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30)).sign(k, hashes.SHA256())
    d = tempfile.mkdtemp()
    kp, cp = os.path.join(d, "k.pem"), os.path.join(d, "c.pem")
    open(kp, "wb").write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    open(cp, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    signer = signers.SimpleSigner.load(kp, cp)
    out = io.BytesIO()
    signers.sign_pdf(IncrementalPdfFileWriter(io.BytesIO(data)), signers.PdfSignatureMetadata(field_name="Assinatura1"), signer=signer, output=out)
    return out.getvalue()


@pytest.fixture(scope="module", autouse=True)
def setup():
    E["uid"], E["h"], E["tok"] = conta("cons")
    E["uid2"], E["h2"], _ = conta("outro")
    E["ppp"] = f"ppp_test{uuid.uuid4().hex[:8]}"
    DB.ppp_analyses.insert_one({"ppp_id": E["ppp"], "analysis_id": E["ppp"], "user_id": E["uid"], "status": "liberado", "conferencia": CONF, "files": ["TEST.pdf"],
                                "value": 300.0, "created_at": datetime.now(timezone.utc)})
    C["ppp"].append(E["ppp"])
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": C["docs"]}})
    DB.ppp_analyses.delete_many({"ppp_id": {"$in": C["ppp"]}})
    for uid in C["users"]:
        for c in ("simulacoes", "servico_pedidos", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---- Teto: unidade
def test_teto_tabela_e_base_prevalece():
    assert correcao.teto((1994, 7)) == 582.86 and correcao.teto((2019, 6)) == 5839.45 and correcao.teto((1994, 6)) is None
    assert correcao.teto((2024, 3), [((2024, 1), 7786.02)]) == 7786.02


def test_teto_base_mesma_competencia_prevalece_mesmo_menor():
    # "a base de normas prevalece": com a mesma data de início, o valor da base deve vencer (mesmo se menor que o da tabela)
    assert correcao.teto((2023, 6), [((2023, 1), 7000.00)]) == 7000.00


def test_media_corrigida_limita_ao_teto():
    inpc = {(2019, m): 0.0 for m in range(1, 13)}
    rem = [{"competencia": "01/2019", "valor": 10000.0}, {"competencia": "02/2019", "valor": 2000.0}]
    r = correcao.media_corrigida(rem, inpc, date(2019, 12, 31))
    assert r["limitados_ao_teto"] == 1 and r["media_centavos"] == int(round((5839.45 + 2000) / 2 * 100)), r


# ---- Teto: API com IA real
def test_documentos_limitados_ao_teto():
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid2"], "slug": "simulacao-beneficio", "nome": "TEST", "centavos": 100, "forma": "PIX", "status": "pago",
                                   "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    C["pedidos"].append(pid)
    linhas = ["CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS  Extrato Previdenciario", "NIT: 123.45678.90-1  CPF: 529.982.247-25  Nome: TEST JOAO TETO",
              "Data de nascimento: 10/05/1965  Sexo: Masculino",
              "Seq 1  Codigo Emp 11.111.111/0001-11  Origem do Vinculo: TEST DIRETORIA ALTA LTDA  Tipo: Empregado",
              "Data Inicio: 01/01/2019  Data Fim: 31/12/2019  Ult. Remun.: 12/2019",
              "Remuneracoes: 01/2019 12.000,00  02/2019 12.000,00  03/2019 12.000,00  04/2019 12.000,00  05/2019 12.000,00  06/2019 12.000,00",
              "07/2019 3.000,00  08/2019 3.000,00  09/2019 3.000,00  10/2019 3.000,00  11/2019 3.000,00  12/2019 3.000,00"]
    r = requests.post(f"{BASE}/upload", files={"file": ("cnis_teto_test.pdf", pdf(linhas), "application/pdf")}, data={"kind": "cnis"}, headers=E["h2"], timeout=60)
    assert r.status_code == 200, r.text
    C["docs"].append(r.json()["doc_id"])
    r = requests.post(f"{BASE}/simulacao/consumidor/documentos", headers=E["h2"], timeout=240)
    assert r.status_code == 200, r.text
    t = r.json()["tempo"]
    print("TEMPO", {k: t.get(k) for k in ("media_centavos", "media_nominal_centavos", "limitados_ao_teto", "corrigido_ate")})
    assert t.get("limitados_ao_teto") == 6, t
    # média corrigida deve partir de (6 x 5839,45 + 6 x 3000)/12 = 4419,73 nominal limitado (corrigido pelo INPC fica acima)
    assert abs(t["media_nominal_centavos"] - 441973) <= 1 and t["media_centavos"] > t["media_nominal_centavos"], t  # nominal já limitado ao teto


# ---- Carta assinada
def test_carta_assinada_ppp_inexistente_404():
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": "ppp_nao_existe"}, files={"file": ("c.pdf", pdf(["x"]), "application/pdf")}, headers=E["h"], timeout=30)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PP-03", r.text


def test_carta_assinada_outro_usuario_404():
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("c.pdf", pdf(["x"]), "application/pdf")}, headers=E["h2"], timeout=30)
    assert r.status_code == 404, r.text


def test_carta_sem_assinatura_422():
    carta = requests.get(f"{BASE}/ppp/carta-correcao", params={"ppp_id": E["ppp"]}, headers=E["h"], timeout=60)
    assert carta.status_code == 200 and carta.content[:4] == b"%PDF", carta.text[:200]
    E["carta"] = carta.content
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("carta.pdf", carta.content, "application/pdf")}, headers=E["h"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PP-05", r.text


def test_get_assinada_antes_404():
    r = requests.get(f"{BASE}/ppp/carta-correcao/assinada", params={"ppp_id": E["ppp"]}, headers=E["h"], timeout=30)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PP-06", r.text


def test_carta_assinada_pyhanko_200_sem_govbr():
    signed = assinado_pyhanko(E["carta"])
    assert b"/ByteRange" in signed
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("carta_assinada.pdf", signed, "application/pdf")}, headers=E["h"], timeout=30)
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["govbr"] is False, r.text
    E["signed"] = signed


def test_carta_com_marcadores_falsos_e_recusada():
    """Iter152: a assinatura é validada (pyhanko); marcador de texto não passa."""
    fake = E["carta"] + b"\n%/Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /ByteRange [0 1 2 3] /Name (AC Final do Governo Federal do Brasil v1 ICP-Brasil)\n"
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("carta_govbr.pdf", fake, "application/pdf")}, headers=E["h"], timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PP-05", r.text


def test_get_carta_assinada_pdf_e_token_query():
    r = requests.get(f"{BASE}/ppp/carta-correcao/assinada", params={"ppp_id": E["ppp"]}, headers=E["h"], timeout=30)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF", r.text[:200]
    r = requests.get(f"{BASE}/ppp/carta-correcao/assinada", params={"ppp_id": E["ppp"], "token": E["tok"]}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    r = requests.get(f"{BASE}/ppp/carta-correcao/assinada", params={"ppp_id": E["ppp"]}, headers=E["h2"], timeout=30)
    assert r.status_code == 404


def test_lista_ppp_carta_assinada_true():
    r = requests.get(f"{BASE}/ppp", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    lst = j if isinstance(j, list) else (j.get("orders") or j.get("items") or [])
    o = next((x for x in lst if x.get("ppp_id") == E["ppp"]), None)
    assert o and o["carta_assinada"] is True and o["tem_conferencia"] is True, j


def test_carta_assinada_nao_pdf_422():
    r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": E["ppp"]}, files={"file": ("x.txt", b"/ByteRange /Sig texto", "text/plain")}, headers=E["h"], timeout=30)
    assert r.status_code == 422, r.text
