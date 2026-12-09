# Iter228: (1) ficha do cliente — ler o CNIS de novo quando a leitura anterior veio sem vínculos (cache vazio ignorado, cache válido mantido, sem cobrança na falha);
# (2) requerimento_beneficio — tempo até 13/11/2019 do CNIS vale como está; avisos de contribuição contínua / meses vazios / tempo demais; regras mudam.
import hashlib, io, os, sys, time
from datetime import date
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
import motores as M  # noqa: E402
from test_iter222_ficha_cliente import OWNER, _cnis_pdf, _up  # noqa: E402

HOJE = date(2026, 12, 10)  # 85 meses desde 13/11/2019
BASE = dict(beneficio="tempo", sexo="m", nascimento="10/05/1966", media_atual="4000,00")


def _req(**d):
    return M.rodar("requerimento_beneficio", dict(BASE, **d), HOJE)


def _txt(r):
    return [a["texto"] for a in r["achados"]]


def _regras(r):
    return {l[0]: l[1] for l in (r.get("tabela") or {}).get("linhas", [])}


# (2) Lógica pura: tempo até a Reforma vale como está
class TestTempoReforma:
    def test_desde(self):
        assert M._meses(date(2019, 11, 13), HOJE) == 85

    def test_continua(self):
        r = _req(tempo_anos="30", tempo_2019_anos="22,92")  # 275 + 85 = 360
        t = _txt(r)
        assert any(x.startswith("Contribuição contínua desde a Reforma: 7 anos e 1 mês") for x in t)
        assert next(a for a in r["achados"] if a["texto"].startswith("Contribuição contínua"))["nivel"] == "ok"
        assert not any("supomos que você contribuiu" in x for x in t)

    def test_continua_tolerancia_1_mes(self):
        for t19 in ("22,84", "23"):  # pos = 84 e 84/86
            assert any("Contribuição contínua" in x for x in _txt(_req(tempo_anos="30", tempo_2019_anos=t19))), t19

    def test_meses_vazios(self):
        r = _req(tempo_anos="34", tempo_2019_anos="33")
        t = next(x for x in _txt(r) if x.startswith("Depois da Reforma há"))
        assert "6 anos e 1 mês sem contribuição" in t and "pagou 1 ano dos 7 anos e 1 mês" in t and "33 anos até a Reforma + 1 ano depois" in t

    def test_tempo_depois_excede(self):
        t = _txt(_req(tempo_anos="30", tempo_2019_anos="20"))
        assert any("passa dos 7 anos e 1 mês" in x for x in t)
        assert not any("Contribuição contínua" in x for x in t)

    def test_sem_tempo_2019_supoe_continua(self):
        t = _txt(_req(tempo_anos="34"))
        assert any("supomos que você contribuiu todo mês desde a Reforma" in x for x in t)
        assert not any(x.startswith("Depois da Reforma há") or x.startswith("Contribuição contínua") for x in t)

    def test_zero_ate_reforma_vale(self):
        t = _txt(_req(tempo_anos="5", tempo_2019_anos="0", beneficio="idade", nascimento="10/05/1960"))
        assert not any("supomos" in x for x in t)  # "0" informado conta como informado

    def test_pedagio_50_muda(self):
        com = _regras(_req(tempo_anos="34", tempo_2019_anos="33"))
        sem = _regras(_req(tempo_anos="34"))
        assert com.get("Pedágio de 50%") == "10/12/2028" and "Pedágio de 50%" not in sem
        assert com["Pedágio de 100%"] == "10/12/2029" and sem["Pedágio de 100%"] == "10/01/2036"

    def test_direito_adquirido_muda(self):
        com = _regras(_req(tempo_anos="36", tempo_2019_anos="35,5"))
        sem = _regras(_req(tempo_anos="36"))
        assert com.get("Direito adquirido: aposentadoria por tempo (com fator)") == "já cumpre"
        assert not any(k.startswith("Direito adquirido") for k in sem)

    def test_tempo_2019_maior_que_total_clamp(self):
        r = _req(tempo_anos="30", tempo_2019_anos="40")
        assert r["tabela"]  # não quebra: limita ao total
        print("aviso p/ 40>30:", [x for x in _txt(r) if "Reforma" in x][:2])

    def test_arredondamento_prefill(self):
        # calculo-dados manda tempo com 2 casas ("1,08" = 13 meses); o motor deveria reconstituir os meses exatos
        perdidos = [m for m in range(1, 480) if int(round(M._n(f"{m / 12:.2f}".replace(".", ",")) * 12)) != m]
        print("meses perdidos com int():", perdidos[:12], len(perdidos))
        assert not perdidos, f"{len(perdidos)} valores de meses perdem 1 mês no round(anos*12) (ex.: {perdidos[:5]})"


# (1) Endpoint: ler o CNIS de novo quando a leitura anterior veio vazia
@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ses.headers.update({"Authorization": f"Bearer {r.json().get('session_token') or r.json().get('token')}"})
    return ses


@pytest.fixture(scope="module")
def criados():
    ids = []
    yield ids
    for cid in ids:
        for d in DB.office_client_docs.find({"client_id": cid}, {"_id": 0, "doc_id": 1}):
            DB.consumos.delete_many({"key": f"leitura:{hashlib.sha256(d['doc_id'].encode()).hexdigest()[:24]}"})
        DB.office_client_docs.delete_many({"client_id": cid})
        DB.office_client_cnis.delete_many({"client_id": cid})
        DB.office_clients.delete_one({"client_id": cid})


def _novo(s, criados, nome):
    r = s.post(f"{BASE_URL}/api/office/clients", json={"name": nome, "contact": "x", "situation": "novo"})
    assert r.status_code == 200, r.text
    criados.append(r.json()["client_id"])
    return r.json()["client_id"]


def _doc(cid):
    return DB.office_client_docs.find_one({"client_id": cid, "kind": "cnis", "deleted_at": None}, {"_id": 0}, sort=[("created_at", -1)])


def _office(cid):
    return DB.office_clients.find_one({"client_id": cid}, {"_id": 0, "office_id": 1})["office_id"]


def _consumo(oid, doc_id):
    h = hashlib.sha256(doc_id.encode()[:200000]).hexdigest()[:24]
    return DB.consumos.count_documents({"office_id": oid, "key": f"leitura:{h}"})


def _pdf_sem_vinculos() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for ln in ["TEST_ Receita de bolo de cenoura (nao e um CNIS)", "Ingredientes: 3 cenouras medias, 4 ovos, 1 xicara de oleo, 2 xicaras de acucar,",
               "2 e meia xicaras de farinha de trigo, 1 colher de sopa de fermento em po.", "Modo de preparo: bata no liquidificador as cenouras, os ovos e o oleo.",
               "Misture o acucar e a farinha, junte o fermento e asse em forno medio por 40 minutos.", "Cobertura: chocolate em po, manteiga, acucar e leite ate engrossar."]:
        c.drawString(40, y, ln)
        y -= 16
    c.save()
    return buf.getvalue()


class TestReler:
    def test_cache_vazio_le_de_novo(self, s, criados):
        cid = _novo(s, criados, "TEST_Cliente Reler iter228")
        assert _up(s, cid, "cnis", _cnis_pdf(), "TEST_cnis.pdf", "application/pdf").status_code == 200
        d = _doc(cid)
        DB.office_client_docs.update_one({"doc_id": d["doc_id"]}, {"$set": {"leitura_ficha": {"vinculos": []}}})  # leitura anterior sem vínculos
        oid = _office(cid)
        n0 = DB.motor_leituras.count_documents({"office_id": oid})
        t0 = time.time()
        r = s.post(f"{BASE_URL}/api/office/clients/{cid}/cnis/ler", timeout=180)
        dt = time.time() - t0
        assert r.status_code == 200, r.text
        vs = r.json()["cnis"]["vinculos"]
        print(f"releitura {dt:.1f}s vinculos:", [v["empregador"] for v in vs])
        assert len(vs) >= 2 and any("ALFA" in v["empregador"].upper() for v in vs)
        assert DB.motor_leituras.count_documents({"office_id": oid}) == n0 + 1  # passou pelo limite (chamou a IA)
        d2 = _doc(cid)
        assert len((d2.get("leitura_ficha") or {}).get("vinculos") or []) >= 2  # gravou a leitura útil
        cn = DB.office_client_cnis.find_one({"client_id": cid}, {"_id": 0})
        assert cn["doc_id"] == d["doc_id"] and len(cn["leitura"]["vinculos"]) >= 2
        pytest.cid = cid

    def test_cache_valido_nao_chama_ia(self, s, criados):
        cid = getattr(pytest, "cid", None)
        if not cid:
            pytest.skip("sem cliente")
        oid = _office(cid)
        DB.office_client_docs.update_one({"client_id": cid, "kind": "cnis"}, {"$set": {"leitura_ficha.vinculos.0.empregador": "TEST_CACHE_MARCA"}})
        n0 = DB.motor_leituras.count_documents({"office_id": oid})
        t0 = time.time()
        r = s.post(f"{BASE_URL}/api/office/clients/{cid}/cnis/ler", timeout=60)
        assert r.status_code == 200, r.text
        assert any(v["empregador"] == "TEST_CACHE_MARCA" for v in r.json()["cnis"]["vinculos"])  # usou o cache
        assert DB.motor_leituras.count_documents({"office_id": oid}) == n0  # sem limite nem IA
        print(f"cache {time.time() - t0:.1f}s")

    def test_leitura_sem_vinculos_fc05_sem_cobranca(self, s, criados):
        cid = _novo(s, criados, "TEST_Cliente NaoCNIS iter228")
        assert _up(s, cid, "cnis", _pdf_sem_vinculos(), "TEST_bolo.pdf", "application/pdf").status_code == 200
        d = _doc(cid)
        oid = _office(cid)
        sub = DB.subscriptions.find_one({"office_id": oid}, {"_id": 0, "ilimitado": 1, "status": 1, "plano": 1})
        print("assinatura:", sub)
        r = s.post(f"{BASE_URL}/api/office/clients/{cid}/cnis/ler", timeout=180)
        print("resposta:", r.status_code, r.text[:200])
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FC-05"
        assert "leitura_ficha" not in _doc(cid)  # não guardou leitura vazia ($unset)
        assert _consumo(oid, d["doc_id"]) == 0  # nada cobrado
        assert DB.office_client_cnis.find_one({"client_id": cid}) is None
        n0 = DB.motor_leituras.count_documents({"office_id": oid})
        r = s.post(f"{BASE_URL}/api/office/clients/{cid}/cnis/ler", timeout=180)  # tenta de novo: lê com a IA outra vez
        assert r.status_code == 422 and DB.motor_leituras.count_documents({"office_id": oid}) == n0 + 1
        assert _consumo(oid, d["doc_id"]) == 0

    def test_cobranca_quando_deu_certo(self, s, criados):
        cid = getattr(pytest, "cid", None)
        if not cid:
            pytest.skip("sem cliente")
        oid = _office(cid)
        sub = DB.subscriptions.find_one({"office_id": oid}, {"_id": 0, "ilimitado": 1, "status": 1}) or {}
        n = _consumo(oid, _doc(cid)["doc_id"])
        if sub.get("ilimitado") and sub.get("status") == "ativa":
            assert n == 1
        else:
            assert n == 0  # plano sem consumo registrado (cobrança não se aplica)
        print("consumos para leitura ok:", n, sub)
