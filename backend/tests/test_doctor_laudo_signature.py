# Doctor laudo upload (CFM / ICP-Brasil signature check) + web static (gzip) regression tests
import datetime
import os
import uuid

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
WEBAPP = "/app/backend/webapp"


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
def doctor_token():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "medico@aposentei.com", "password": "Medico2026"})
    if r.status_code != 200:
        pytest.skip("doctor login failed")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def test_order(db):
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    oid = f"TEST_ord_{uuid.uuid4().hex[:8]}"
    uid = f"TEST_user_{uuid.uuid4().hex[:8]}"
    db.laudo_orders.insert_one({"order_id": oid, "doctor_id": doc["doctor_id"], "user_id": uid, "status": "agendado",
                                "client_name": "TEST_Paciente", "doctor_name": "Dr. Teste Médico", "doctor_fee": 100.0,
                                "scheduled_at": datetime.datetime.utcnow() + datetime.timedelta(days=2),
                                "created_at": datetime.datetime.utcnow()})
    yield {"order_id": oid, "user_id": uid}
    db.laudo_orders.delete_one({"order_id": oid})
    db.documents.delete_many({"user_id": uid})
    db.notifications.delete_many({"user_id": uid})


def _up(tok, oid, data, name="laudo.pdf", ct="application/pdf"):
    return requests.post(f"{BASE_URL}/api/doctor/orders/{oid}/done", headers={"Authorization": f"Bearer {tok}"},
                         files={"file": (name, data, ct)})


UNSIGNED_PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


class TestDoctorLaudo:
    def test_orders_list_contains_test_order(self, doctor_token, test_order):
        r = requests.get(f"{BASE_URL}/api/doctor/orders", headers={"Authorization": f"Bearer {doctor_token}"})
        assert r.status_code == 200
        assert any(o["order_id"] == test_order["order_id"] for o in r.json())

    def test_unsigned_pdf_rejected(self, doctor_token, test_order):
        r = _up(doctor_token, test_order["order_id"], UNSIGNED_PDF)
        assert r.status_code == 400 and r.json()["detail"] == "laudo_sem_assinatura"

    def test_non_pdf_rejected(self, doctor_token, test_order):
        r = _up(doctor_token, test_order["order_id"], b"hello world", "x.txt", "text/plain")
        assert r.status_code == 400 and r.json()["detail"] == "laudo_precisa_pdf"

    def test_empty_rejected(self, doctor_token, test_order):
        r = _up(doctor_token, test_order["order_id"], b"")
        assert r.status_code == 400 and r.json()["detail"] == "empty_file"

    def test_fake_byterange_rejected(self, doctor_token, test_order):
        pdf = UNSIGNED_PDF + b"/ByteRange [0 10 20 5] /Contents <zz>\n"
        r = _up(doctor_token, test_order["order_id"], pdf)
        assert r.status_code == 400 and r.json()["detail"] == "laudo_sem_assinatura"

    def test_unknown_order_404(self, doctor_token):
        r = _up(doctor_token, "TEST_nao_existe", UNSIGNED_PDF)
        assert r.status_code == 404

    def test_requires_auth(self, test_order):
        r = requests.post(f"{BASE_URL}/api/doctor/orders/{test_order['order_id']}/done", files={"file": ("a.pdf", UNSIGNED_PDF, "application/pdf")})
        assert r.status_code in (401, 403)

    def test_self_signed_fake_icp_cert_is_accepted_SECURITY(self, doctor_token, test_order, db):
        """Forged self-signed cert with O=ICP-Brasil, signature not covering the bytes: documents current (weak) behavior."""
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import pkcs7
        from cryptography.x509.oid import NameOID
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ICP-Brasil"), x509.NameAttribute(NameOID.COMMON_NAME, "TEST_FORJADO")])
        now = datetime.datetime.utcnow()
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=30)).sign(key, hashes.SHA256()))
        sig = pkcs7.PKCS7SignatureBuilder().set_data(b"unrelated").add_signer(cert, key, hashes.SHA256()).sign(serialization.Encoding.DER, [pkcs7.PKCS7Options.DetachedSignature])
        hexsig = sig.hex().encode()
        head = UNSIGNED_PDF + b"/ByteRange [0 AAAAAAAAAA BBBBBBBBBB CCCCCCCCCC] /Contents "
        a_len = len(head)
        contents = b"<" + hexsig + b"0" * 64 + b">"
        tail = b"\n%%EOF\n"
        c = a_len + len(contents)
        total = c + len(tail)
        head = head.replace(b"AAAAAAAAAA", str(a_len).rjust(10).encode()).replace(b"BBBBBBBBBB", str(c).rjust(10).encode()).replace(b"CCCCCCCCCC", str(len(tail)).rjust(10).encode())
        pdf = head + contents + tail
        assert len(pdf) == total
        r = _up(doctor_token, test_order["order_id"], pdf)
        print("forged-signature response:", r.status_code, r.text[:200])
        # Record result; a robust validator should reject this (400). Accepted => security gap.
        assert r.status_code == 400, f"Forged self-signed 'ICP-Brasil' certificate accepted: {r.text}"


class TestWebStatic:
    def _entry(self):
        d = f"{WEBAPP}/_expo/static/js/web/"
        return next(f for f in os.listdir(d) if f.startswith("entry-") and f.endswith(".js"))

    def test_js_gzip(self):
        r = requests.get(f"{BASE_URL}/api/web/_expo/static/js/web/{self._entry()}", headers={"Accept-Encoding": "gzip"}, stream=True)
        assert r.status_code == 200 and r.headers.get("content-encoding") == "gzip"

    def test_js_cache_header_local(self):
        r = requests.get(f"http://localhost:8001/api/web/_expo/static/js/web/{self._entry()}", headers={"Accept-Encoding": "gzip"}, stream=True)
        assert "max-age=31536000" in r.headers.get("cache-control", "")

    def test_icon_font_served_from_vendor(self):
        p = "assets/vendor/@react-native-vector-icons/material-design-icons/fonts/"
        f = next(x for x in os.listdir(f"{WEBAPP}/{p}") if x.endswith(".ttf"))
        r = requests.get(f"{BASE_URL}/api/web/{p}{f}")
        assert r.status_code == 200 and len(r.content) > 100000

    def test_no_node_modules_paths(self):
        assert not os.path.isdir(f"{WEBAPP}/assets/node_modules")

    def test_spa_fallback(self):
        r = requests.get(f"{BASE_URL}/api/web/admin/client/xyz")
        assert r.status_code == 200 and "<html" in r.text
