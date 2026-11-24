# Iter 62: doctor laudo — cryptographically VALID PAdES signature with self-signed 'ICP-Brasil' cert must be rejected; size limit
import datetime
import os
import uuid
from io import BytesIO

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")


def _env(key):
    for line in open("/app/backend/.env"):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


@pytest.fixture(scope="module")
def db():
    c = MongoClient(_env("MONGO_URL"))
    yield c[_env("DB_NAME")]
    c.close()


@pytest.fixture(scope="module")
def tok():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "medico@aposentei.com", "password": "Medico2026"})
    if r.status_code != 200:
        pytest.skip("doctor login failed")
    return r.json()["session_token"]


@pytest.fixture()
def order(db):
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    oid, uid = f"TEST_ord_{uuid.uuid4().hex[:8]}", f"TEST_user_{uuid.uuid4().hex[:8]}"
    db.laudo_orders.insert_one({"order_id": oid, "doctor_id": doc["doctor_id"], "user_id": uid, "status": "agendado",
                                "client_name": "TEST_Paciente", "doctor_name": "Dr. Teste", "doctor_fee": 100.0,
                                "scheduled_at": datetime.datetime.utcnow() + datetime.timedelta(days=2),
                                "created_at": datetime.datetime.utcnow()})
    yield oid
    db.laudo_orders.delete_one({"order_id": oid})
    db.documents.delete_many({"user_id": uid})
    db.notifications.delete_many({"user_id": uid})


def _signed_pdf_selfsigned():
    """Real PAdES signature (intact) by a self-signed cert named ICP-Brasil."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko.keys import load_cert_from_pemder, load_private_key_from_pemder_data
    from pyhanko_certvalidator.registry import SimpleCertificateStore
    from pyhanko.pdf_utils.writer import PdfFileWriter
    from pyhanko.pdf_utils import generic

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ICP-Brasil"),
                      x509.NameAttribute(NameOID.COMMON_NAME, "TEST_AC Raiz Brasileira v10")])
    now = datetime.datetime.utcnow()
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.KeyUsage(True, True, False, False, False, True, True, False, False), critical=True)
            .sign(key, hashes.SHA256()))
    open("/tmp/ss.crt", "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    kpem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    signer = signers.SimpleSigner(signing_cert=load_cert_from_pemder("/tmp/ss.crt"),
                                  signing_key=load_private_key_from_pemder_data(kpem, None),
                                  cert_registry=SimpleCertificateStore.from_certs([]))
    w = PdfFileWriter()
    page = generic.DictionaryObject({generic.NameObject("/Type"): generic.NameObject("/Page"),
                                     generic.NameObject("/MediaBox"): generic.ArrayObject([generic.NumberObject(0)] * 2 + [generic.NumberObject(595), generic.NumberObject(842)])})
    w.insert_page(page)
    buf = BytesIO()
    w.write(buf)
    buf.seek(0)
    out = signers.sign_pdf(IncrementalPdfFileWriter(buf), signers.PdfSignatureMetadata(field_name="Sig1"), signer=signer)
    return out.getvalue()


class TestLaudoRealSignature:
    def test_valid_selfsigned_icp_named_rejected(self, tok, order):
        pdf = _signed_pdf_selfsigned()
        r = requests.post(f"{BASE_URL}/api/doctor/orders/{order}/done", headers={"Authorization": f"Bearer {tok}"},
                          files={"file": ("laudo.pdf", pdf, "application/pdf")}, timeout=90)
        print("selfsigned-valid:", r.status_code, r.text[:200])
        assert r.status_code == 400
        assert r.json().get("detail") == "assinatura_nao_icp"

    def test_oversize_rejected_413(self, tok, order):
        big = b"%PDF-1.4\n" + b"0" * (21 * 1024 * 1024)
        r = requests.post(f"{BASE_URL}/api/doctor/orders/{order}/done", headers={"Authorization": f"Bearer {tok}"},
                          files={"file": ("laudo.pdf", big, "application/pdf")}, timeout=120)
        print("oversize:", r.status_code, r.text[:200])
        assert r.status_code == 413
        assert r.json().get("detail") == "arquivo_grande"
