# Iter423: regra financeira — leitura por IA gasta crédito (nota de fornecedor XML x PDF/foto; questionário da peça exige serviço consumido)
import io, os, uuid
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
S = {"users": [], "offices": []}


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i423{tag}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i423 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}"}


def mk_office(h, name, kind="escritorio", sub=True):
    r = requests.post(f"{API}/offices", headers={**h, "Content-Type": "application/json"}, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    S["offices"].append(oid)
    if sub and not DB.subscriptions.find_one({"office_id": oid}):
        DB.subscriptions.insert_one({"office_id": oid, "ilimitado": True, "status": "ativa", "plano": "escritorio", "TEST_i423": True})
    return oid


XML = (b'<?xml version="1.0" encoding="UTF-8"?><nfeProc><NFe><infNFe Id="NFe1"><ide><nNF>4231</nNF><dhEmi>2026-12-01T10:00:00-03:00</dhEmi></ide>'
       b'<emit><CNPJ>11222333000181</CNPJ><xNome>TEST_Fornecedor XML</xNome></emit><total><ICMSTot><vNF>150.00</vNF></ICMSTot></total></infNFe></NFe></nfeProc>')


def _png():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (700, 360), "white")
    d = ImageDraw.Draw(im)
    for i, t in enumerate(["NOTA FISCAL DE SERVICO ELETRONICA", f"Numero: 98{uuid.uuid4().int % 1000}", "Emitente: TEST Fornecedor Foto LTDA",
                           "CNPJ: 11.222.333/0001-81", "Data de emissao: 01/12/2026", "Valor total: R$ 250,00"]):
        d.text((20, 20 + i * 50), t, fill="black")
    b = io.BytesIO(); im.save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module")
def env():
    _, h = mk_user("dono")
    oid = mk_office(h, "TEST_i423 Escritorio")
    hh = {**h, "X-Office-Id": oid}
    yield {"h": hh, "oid": oid}
    for o in S["offices"]:
        for c in ("consumos", "office_cases", "peca_questionarios", "teste_gratis", "office_members", "office_invites", "fornecedores"):
            DB[c].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o, "TEST_i423": True})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


def _leituras(oid):
    return DB.consumos.count_documents({"office_id": oid, "key": {"$regex": "^leitura:"}})


class TestNotaFornecedor:
    def test_xml_nao_cobra(self, env):
        r = requests.post(f"{API}/office/fornecedores/nota/ler", headers=env["h"], files={"file": ("n.xml", XML, "text/xml")}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json().get("fonte") == "xml"
        assert _leituras(env["oid"]) == 0

    def test_foto_cobra_uma_vez(self, env):
        png = _png()
        antes = _leituras(env["oid"])
        r = requests.post(f"{API}/office/fornecedores/nota/ler", headers=env["h"], files={"file": ("n.png", png, "image/png")}, timeout=120)
        assert r.status_code == 200, r.text
        assert r.json().get("fonte") == "ia"
        assert _leituras(env["oid"]) == antes + 1
        c = DB.consumos.find_one({"office_id": env["oid"], "key": {"$regex": "^leitura:"}}, {"_id": 0})
        assert c["servico"] == "leitura:nota-fornecedor" and c["status"] in ("ilimitado", "ilimitado_extra")
        r2 = requests.post(f"{API}/office/fornecedores/nota/ler", headers=env["h"], files={"file": ("n.png", png, "image/png")}, timeout=120)
        assert r2.status_code == 200, r2.text
        assert _leituras(env["oid"]) == antes + 1  # mesmo arquivo: sem nova cobrança


class TestQuestionarioCredito:
    @pytest.fixture(scope="class")
    def case_id(self, env):
        r = requests.post(f"{API}/office/cases", headers={**env["h"], "Content-Type": "application/json"}, json={"title": "TEST_i423 caso"}, timeout=30)
        assert r.status_code in (200, 201), r.text
        return r.json()["case_id"]

    def _q(self, env, cid, slug):
        return requests.post(f"{API}/office/cases/{cid}/pecas/questionario", headers={**env["h"], "Content-Type": "application/json"},
                             json={"slug": slug, "relato": "curto"}, timeout=60)

    def test_sem_consumo_402(self, env, case_id):
        r = self._q(env, case_id, "recurso-indeferimento")
        assert r.status_code == 402 and r.json().get("detail") == "servico_nao_consumido", r.text

    def test_debitado_passa_portao(self, env, case_id):
        DB.consumos.insert_one({"office_id": env["oid"], "key": f"TEST_i423_{uuid.uuid4().hex}", "servico": "recurso-negativa", "status": "debitado",
                                "creditos": 1, "at": datetime.now(timezone.utc)})
        r = self._q(env, case_id, "recurso-negativa")
        assert r.status_code == 422 and r.json().get("detail") == "relato_curto", r.text  # passou do crédito, parou no relato

    def test_assinante_ilimitado_apos_consumir(self, env, case_id):
        """Assinante ilimitado consome o serviço (status 'ilimitado') e depois abre o questionário: deveria passar do portão."""
        c = requests.post(f"{API}/office/billing/consume", headers={**env["h"], "Content-Type": "application/json"},
                          json={"key": f"TEST_i423_{uuid.uuid4().hex}", "servico": "recurso-indeferimento"}, timeout=30)
        assert c.status_code == 200, c.text
        print("consume status:", c.json().get("status"))
        r = self._q(env, case_id, "recurso-indeferimento")
        assert r.status_code == 422, f"assinante bloqueado após consumir: {r.status_code} {r.text}"
