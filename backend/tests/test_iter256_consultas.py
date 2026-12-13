# Iter 256: reteste das correções da 255 — consulta por caso, limites, kind pelo nome, $push atômico, 422 sem arquivo, apoio 403
import io
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CRIADAS, USERS, OFFICES, CASOS = set(), [], [], []
TE = "leitura-cnis-ppp"
MOTOR = "planejamento-empresario"


def _pdf(txt="TEST_ doc") -> bytes:
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, f"{txt} {uuid.uuid4().hex}")
    c.showPage()
    c.save()
    return buf.getvalue()


def _up(h, slug, case_id, nomes, kind=""):
    files = [("file", (n, _pdf(n), "application/pdf")) for n in nomes]
    data = {"case_id": case_id or ""}
    if kind:
        data["kind"] = kind
    r = requests.post(f"{API}/office/consultas/servico/{slug}/arquivos", headers=h, data=data, files=files, timeout=90)
    if r.ok and r.json().get("consulta_id"):
        CRIADAS.add(r.json()["consulta_id"])
    return r


def _get(h, slug, case_id):
    return requests.get(f"{API}/office/consultas/servico/{slug}", headers=h, params={"case_id": case_id or ""}, timeout=30)


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"owner login {r.status_code}")
    t = r.json()
    return {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}


@pytest.fixture(scope="module")
def casos(owner):
    """Dois casos TEST_ novos (A e B) no escritório de teste: consultas limpas para cada teste."""
    out = []
    for n in ("A", "B", "C", "D"):
        r = requests.post(f"{API}/office/cases", headers=owner, json={"title": f"TEST_ caso iter256 {n}"}, timeout=30)
        assert r.status_code == 200, r.text[:200]
        out.append(r.json()["case_id"])
    CASOS.extend(out)
    return out


@pytest.fixture(scope="module", autouse=True)
def limpeza(owner):
    yield
    for cid in CRIADAS:
        requests.post(f"{API}/office/consultas/{cid}/concluir", headers=owner, timeout=30)
    for c in CASOS:
        db.office_cases.delete_one({"case_id": c, "title": {"$regex": "^TEST_ caso iter256"}})
    for o in OFFICES:
        for col in ("office_clients", "office_members", "office_cases", "office_invites", "acesso_espaco_log"):
            db[col].delete_many({"office_id": o})
        db.offices.delete_one({"office_id": o})
    for e in USERS:
        db.users.delete_one({"email": e})


class TestConsultaPorCaso:
    def test_index_uma_aberta(self, owner, casos):
        _up(owner, TE, casos[0], ["cnis.pdf"])
        idx = db.consultas.index_information()
        assert "uma_aberta_v2" in idx, list(idx)
        assert idx["uma_aberta_v2"].get("unique") and idx["uma_aberta_v2"].get("partialFilterExpression") == {"status": "em_andamento"}

    def test_isolamento_caso_a_b(self, owner, casos):
        a, b = casos[0], casos[1]
        r = _up(owner, TE, a, ["TEST_cnis_caso_a.pdf"])
        assert r.status_code == 200, r.text[:200]
        ca = _get(owner, TE, a).json()
        assert ca.get("case_id") == a and any(x["nome"] == "TEST_cnis_caso_a.pdf" for x in ca["arquivos"])
        cb = _get(owner, TE, b).json()
        assert not cb or not any(x["nome"] == "TEST_cnis_caso_a.pdf" for x in cb.get("arquivos", [])), cb
        sem = _get(owner, TE, "").json()
        assert not any(x["nome"] == "TEST_cnis_caso_a.pdf" for x in (sem or {}).get("arquivos", []))

    def test_lista_mostra_cliente_caso(self, owner, casos):
        lst = requests.get(f"{API}/office/consultas", headers=owner, timeout=30).json()
        it = next((x for x in lst if x.get("case_id") == casos[0] and x["slug"] == TE), None)
        assert it and it["caso"].startswith("TEST_ caso iter256") and "client_id" in it

    def test_upload_caso_alheio(self, owner):
        assert _up(owner, TE, "case_naoexiste123", ["x.pdf"]).status_code == 404


class TestKindELimites:
    def test_kind_pelo_nome(self, owner, casos):
        nomes = ["Extrato_CNIS.pdf", "carteira_trabalho.pdf", "PPP_empresa.pdf", "laudo_ltcat.pdf", "contracheque_jan.pdf", "carne_gps.pdf", "outro.pdf"]
        r = _up(owner, TE, casos[1], nomes)
        assert r.status_code == 200, r.text[:200]
        kinds = {a["nome"]: a["kind"] for a in r.json()["arquivos"]}
        assert kinds == {"Extrato_CNIS.pdf": "cnis", "carteira_trabalho.pdf": "ctps", "PPP_empresa.pdf": "ppp", "laudo_ltcat.pdf": "ltcat",
                         "contracheque_jan.pdf": "holerite", "carne_gps.pdf": "carne", "outro.pdf": ""}, kinds

    def test_kind_explicito_vence(self, owner, casos):
        r = _up(owner, "mapa-tecnico-tempo-especial", casos[1], ["qualquer.pdf"], kind="ppp")
        assert r.status_code == 200 and r.json()["arquivos"][-1]["kind"] == "ppp"

    def test_te_ate_20(self, owner, casos):
        r = _up(owner, TE, casos[2], [f"ppp_{i}.pdf" for i in range(22)])
        assert r.status_code == 200, r.text[:200]
        arq = r.json()["arquivos"]
        assert len(arq) == 20 and arq[-1]["nome"] == "ppp_21.pdf"
        assert len(_get(owner, TE, casos[2]).json()["arquivos"]) == 20

    def test_motor_ate_6(self, owner, casos):
        r = _up(owner, MOTOR, casos[2], [f"holerite_{i}.pdf" for i in range(8)])
        assert r.status_code == 200, r.text[:200]
        arq = r.json()["arquivos"]
        assert len(arq) == 6 and [a["nome"] for a in arq] == [f"holerite_{i}.pdf" for i in range(2, 8)]


class TestTirarApagaLeitura:
    def test_delete_remove_leitura(self, owner, casos):
        r = _up(owner, MOTOR, casos[3], ["TEST_cnis_tirar.pdf", "TEST_ctps_tirar.pdf"])
        c = r.json()
        db.consultas.update_one({"consulta_id": c["consulta_id"]}, {"$set": {"leitura": {"cruzamento": [{"assunto": "TEST_", "usado": "x"}]}, "lido_em": c["atualizado_em"]}})
        assert "leitura" in _get(owner, MOTOR, casos[3]).json()
        aid = c["arquivos"][0]["arq_id"]
        d = requests.delete(f"{API}/office/consultas/{c['consulta_id']}/arquivos/{aid}", headers=owner, timeout=30)
        assert d.status_code == 200, d.text[:200]
        j = d.json()
        assert "leitura" not in j and "lido_em" not in j and [a["arq_id"] for a in j["arquivos"]] != [aid] and len(j["arquivos"]) == 1
        g = _get(owner, MOTOR, casos[3]).json()
        assert "leitura" not in g and len(g["arquivos"]) == 1


class TestConcorrencia:
    def test_dois_uploads_simultaneos(self, owner, casos):
        slug = "mapa-tecnico-tempo-especial"
        for rodada in range(3):
            case = casos[rodada]  # par (slug, caso) ainda sem consulta aberta para os 2 primeiros
            antes = len((_get(owner, slug, case).json() or {}).get("arquivos", []))
            with ThreadPoolExecutor(4) as ex:
                rs = list(ex.map(lambda i: _up(owner, slug, case, [f"TEST_cnis_conc_{rodada}_{i}.pdf"]), range(4)))
            assert all(r.status_code == 200 for r in rs), [r.text[:100] for r in rs]
            n = db.consultas.count_documents({"slug": slug, "case_id": case, "status": "em_andamento"})
            assert n == 1, f"rodada {rodada}: {n} consultas abertas"
            g = _get(owner, slug, case).json()
            assert len(g["arquivos"]) == min(antes + 4, 20), f"rodada {rodada}: {len(g['arquivos'])} arquivos"


class TestLer422:
    def test_office_ler_sem_arquivo_422(self, owner):
        case = requests.post(f"{API}/office/cases", headers=owner, json={"title": "TEST_ caso iter256 ler"}, timeout=30).json()["case_id"]
        CASOS.append(case)
        n0 = db.motor_leituras.count_documents({})
        t = time.time()
        r = requests.post(f"{API}/office/motores/{MOTOR}/ler", headers=owner, data={"case_id": case}, files={"x": (None, "")}, timeout=60)
        assert r.status_code == 422, r.text[:300]
        assert time.time() - t < 10 and db.motor_leituras.count_documents({}) == n0  # não chamou IA
        c = db.consultas.find_one({"slug": MOTOR, "case_id": case, "status": "em_andamento"}, {"_id": 0, "consulta_id": 1})
        if c:
            CRIADAS.add(c["consulta_id"])
        print("consulta vazia criada pelo 422:", bool(c))

    def test_consumidor_ler_sem_arquivo(self):
        t = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30).json()
        h = {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}
        r = requests.post(f"{API}/motores/simulacao-aposentadoria/ler", headers=h, files={"x": (None, "")}, timeout=60)
        print("consumidor ler", r.status_code, r.text[:200])
        assert r.status_code in (402, 403, 422), r.text[:200]


class TestApoio:
    def test_apoio_403(self):
        def user():
            e = f"test_i256_{uuid.uuid4().hex[:8]}@example.org"
            r = requests.post(f"{API}/auth/signup", json={"email": e, "password": "Senha12345!", "name": "TEST_ i256", "phone": "11987654321", "accept_terms": True}, timeout=30)
            if r.status_code != 200:
                pytest.skip(f"signup {r.status_code} {r.text[:100]}")
            USERS.append(e)
            return e, {"Authorization": f"Bearer {r.json()['session_token']}"}
        ea, ha = user()
        eb, hb = user()
        o = requests.post(f"{API}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ i256 apoio"}, headers=ha, timeout=30)
        assert o.status_code == 200, o.text[:200]
        OFFICES.append(o.json()["office_id"])
        tok = requests.post(f"{API}/office/invites", json={"email": eb, "role": "apoio"}, headers=ha, timeout=30).json()["invite_token"]
        assert requests.post(f"{API}/convites/{tok}/aceitar", headers=hb, timeout=30).status_code == 200
        up = requests.post(f"{API}/office/consultas/servico/{TE}/arquivos", headers=ha, files=[("file", ("cnis.pdf", _pdf(), "application/pdf"))], timeout=60)
        assert up.status_code == 200, up.text[:200]
        cid, aid = up.json()["consulta_id"], up.json()["arquivos"][0]["arq_id"]
        assert requests.get(f"{API}/office/consultas/servico/{TE}", headers=hb, timeout=30).status_code == 403
        assert requests.get(f"{API}/office/consultas/{cid}/arquivos/{aid}", headers=hb, timeout=30).status_code == 403
        assert requests.delete(f"{API}/office/consultas/{cid}/arquivos/{aid}", headers=hb, timeout=30).status_code == 403
        assert requests.get(f"{API}/office/consultas/{cid}/arquivos/{aid}", headers=ha, timeout=30).status_code == 200
        conc = requests.post(f"{API}/office/consultas/{cid}/concluir", headers=hb, timeout=30)
        print("apoio concluir:", conc.status_code)
        lst = requests.get(f"{API}/office/consultas", headers=hb, timeout=30)
        print("apoio lista:", lst.status_code, lst.text[:150])
        db.consultas.delete_many({"office_id": OFFICES[-1]})
