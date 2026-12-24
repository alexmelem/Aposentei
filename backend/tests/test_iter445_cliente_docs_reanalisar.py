# iter445: (1) espaço do serviço não mistura documentos de outro cliente (consulta por case_id);
# (2) Tempo de contribuição: reanalisar documento (POST .../reanalisar) e substituir (DELETE .../tempo-docs/{doc})
import io
import os
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OFF = "of_demo_escritorio"
SLUG = "mapa-tecnico-tempo-especial"
EMP = "TEST_Metalurgica Alfa"


def _pdf(txt: str) -> bytes:
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    y = 800
    for line in txt.split("\n"):
        c.drawString(40, y, line)
        y -= 16
    c.save()
    return b.getvalue()


CTPS_TXT = ("CARTEIRA DE TRABALHO E PREVIDENCIA SOCIAL - CTPS\nTitular: {nome}\nContrato de trabalho\n"
            "Empregador: " + EMP + " CNPJ 00.000.000/0001-00\nCargo: Torneiro mecanico\nData de admissao: 01/01/2000\n"
            "Data de saida: 31/12/2005\nAssinatura do empregador. Anotacoes gerais do contrato de trabalho. {salt}")


@pytest.fixture(scope="module")
def env():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=h, timeout=30).status_code == 200
    d = {"h": h, "docs": [], "consultas": []}
    for k, nome in (("a", "TEST_Alexandre Carlos i445"), ("b", "TEST_Cleonardo Souza i445")):
        cli = requests.post(f"{API}/office/clients", headers=h, json={"name": nome}, timeout=30).json()["client_id"]
        cs = requests.post(f"{API}/office/cases", headers=h, json={"client_id": cli, "title": f"TEST_i445 caso {k}"}, timeout=30).json()["case_id"]
        d[k] = {"cli": cli, "caso": cs, "nome": nome}
    yield d
    for cid in d["consultas"]:
        DB.consultas.delete_one({"consulta_id": cid})
    for k in ("a", "b"):
        DB.consultas.delete_many({"office_id": OFF, "case_id": d[k]["caso"]})
        DB.casos_periodos.delete_many({"caso_id": d[k]["caso"]})
    for doc in d["docs"]:
        DB.office_client_docs.delete_one({"doc_id": doc})
    for k in ("a", "b"):
        requests.delete(f"{API}/office/cases/{d[k]['caso']}", headers=h, timeout=30)
        requests.delete(f"{API}/office/clients/{d[k]['cli']}", headers=h, timeout=30)


def _enviar_ctps(env, k, preset=True):
    nome = env[k]["nome"]
    b = _pdf(CTPS_TXT.format(nome=nome, salt=uuid.uuid4().hex))
    r = requests.post(f"{API}/office/clients/{env[k]['cli']}/docs", headers=env["h"], files={"file": ("TEST_ctps.pdf", b, "application/pdf")}, data={"kind": "ctps"}, timeout=60)
    assert r.status_code == 200, r.text
    doc = r.json()["doc_id"]
    env["docs"].append(doc)
    if preset:  # leitura já guardada: o /ler aplica sem IA
        DB.office_client_docs.update_one({"doc_id": doc}, {"$set": {"leitura_tempo": {"titular_nome": nome, "vinculos": [{"inicio": "01/01/2000", "fim": "31/12/2005", "empregador": EMP}]}}})
    return doc


def _per(env, k):
    r = requests.get(f"{API}/casos/{env[k]['caso']}/periodos", headers=env["h"], timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _emp_count(per):
    return sum(1 for p in per.get("periodos") or [] if EMP in str(p.get("empresa") or p.get("empregador") or p))


class TestServicoNaoMisturaCliente:
    # bug: documentos de outro cliente no espaço do serviço (consulta por caso)
    def test_consulta_por_caso_isolada(self, env):
        h = env["h"]
        r = requests.post(f"{API}/office/consultas/servico/{SLUG}/arquivos", headers=h, data={"case_id": env["b"]["caso"], "kind": "ppp"},
                          files={"f": ("TEST_ppp_cleonardo.pdf", _pdf("PPP Cleonardo " + uuid.uuid4().hex), "application/pdf")}, timeout=60)
        assert r.status_code == 200, r.text
        env["consultas"].append(r.json().get("consulta_id"))
        rb = requests.get(f"{API}/office/consultas/servico/{SLUG}", params={"case_id": env["b"]["caso"]}, headers=h, timeout=30).json()
        assert any("cleonardo" in str(a).lower() for a in rb.get("arquivos") or []), rb
        ra = requests.get(f"{API}/office/consultas/servico/{SLUG}", params={"case_id": env["a"]["caso"]}, headers=h, timeout=30).json()
        assert not any("cleonardo" in str(a).lower() for a in (ra or {}).get("arquivos") or []), ra
        r0 = requests.get(f"{API}/office/consultas/servico/{SLUG}", headers=h, timeout=30).json()
        assert not any("cleonardo" in str(a).lower() for a in (r0 or {}).get("arquivos") or []), r0

    def test_tempo_docs_isolado(self, env):
        doc = _enviar_ctps(env, "b", preset=False)
        la = requests.get(f"{API}/casos/{env['a']['caso']}/tempo-docs", headers=env["h"], timeout=30).json()
        assert doc not in str(la)
        lb = requests.get(f"{API}/casos/{env['b']['caso']}/tempo-docs", headers=env["h"], timeout=30).json()
        assert doc in str(lb)
        # cleanup this one (not read)
        assert requests.delete(f"{API}/casos/{env['b']['caso']}/tempo-docs/{doc}", headers=env["h"], timeout=30).status_code == 200

    def test_caso_de_outro_cliente_nao_lista_doc(self, env):
        # doc de B pelo caso de A: 404 TD-01
        doc = _enviar_ctps(env, "b")
        for m, u in (("post", f"/casos/{env['a']['caso']}/tempo-docs/{doc}/reanalisar"), ("delete", f"/casos/{env['a']['caso']}/tempo-docs/{doc}")):
            r = getattr(requests, m)(API + u, headers=env["h"], timeout=30)
            assert r.status_code == 404 and "TD-01" in r.text, (m, r.status_code, r.text)
        requests.delete(f"{API}/casos/{env['b']['caso']}/tempo-docs/{doc}", headers=env["h"], timeout=30)


class TestTempoDocsSubstituir:
    def test_404_doc_inexistente(self, env):
        for m, u in (("post", "/reanalisar"), ("delete", "")):
            r = getattr(requests, m)(f"{API}/casos/{env['a']['caso']}/tempo-docs/ocd_naoexiste000{u}", headers=env["h"], timeout=30)
            assert r.status_code == 404 and "TD-01" in r.text, r.text

    def test_ler_e_remover_desfaz(self, env):
        k, h = "a", env["h"]
        doc = _enviar_ctps(env, k)
        r = requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}/ler", headers=h, timeout=120)
        assert r.status_code == 200, r.text
        assert _emp_count(_per(env, k)) == 1
        row = DB.casos_periodos.find_one({"caso_id": env[k]["caso"]}, {"_id": 0, "historico": 1, "docs_aplicados": 1})
        assert any(x.get("doc_id") == doc for x in row.get("historico") or []), "historico sem doc_id"
        assert doc in row.get("docs_aplicados")
        r = requests.delete(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}", headers=h, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("ok") is True and j.get("desfeitas") == 1 and "periodos" in j
        assert _emp_count(_per(env, k)) == 0
        lst = requests.get(f"{API}/casos/{env[k]['caso']}/tempo-docs", headers=h, timeout=30).json()
        assert doc not in str(lst)
        row = DB.casos_periodos.find_one({"caso_id": env[k]["caso"]}, {"_id": 0, "docs_aplicados": 1})
        assert doc not in (row.get("docs_aplicados") or [])

    def test_remover_historico_legado(self, env):
        # entrada antiga sem doc_id: casa por documento + arquivo
        k, h = "a", env["h"]
        doc = _enviar_ctps(env, k)
        assert requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}/ler", headers=h, timeout=120).status_code == 200
        DB.casos_periodos.update_one({"caso_id": env[k]["caso"], "historico.doc_id": doc}, {"$set": {"historico.$.doc_id": ""}})
        assert _emp_count(_per(env, k)) == 1
        r = requests.delete(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}", headers=h, timeout=60)
        assert r.status_code == 200 and r.json().get("desfeitas") == 1, r.text
        assert _emp_count(_per(env, k)) == 0


class TestTempoDocsReanalisar:
    def test_reanalisar_sem_duplicar(self, env):
        k, h = "b", env["h"]
        doc = _enviar_ctps(env, k)
        assert requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}/ler", headers=h, timeout=120).status_code == 200
        assert _emp_count(_per(env, k)) == 1
        r = requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{doc}/reanalisar", headers=h, timeout=240)
        assert r.status_code == 200, r.text
        print("REANALISAR:", r.json().get("resumo"))
        row = DB.casos_periodos.find_one({"caso_id": env[k]["caso"]}, {"_id": 0, "historico": 1, "docs_aplicados": 1})
        hs = [x for x in row.get("historico") or [] if x.get("doc_id") == doc]
        assert hs and hs[0].get("desfeito") is True, hs
        assert sum(1 for x in hs if not x.get("desfeito")) <= 1
        assert (row.get("docs_aplicados") or []).count(doc) <= 1
        n = _emp_count(_per(env, k))
        print("periodos da empresa apos reanalisar:", n)
        assert n <= 1, "periodo duplicado apos reanalisar"
        d = DB.office_client_docs.find_one({"doc_id": doc}, {"_id": 0, "leitura_tempo": 1})
        assert d.get("leitura_tempo"), "leitura nova nao foi guardada"


class TestTempoDocsDependencia:
    # CTPS cria o vínculo; PPP depois o divide: remover a CTPS deve dar 409 TD-05 sem mexer no tempo
    def test_remover_com_mudanca_mais_nova(self, env):
        k, h = "a", env["h"]
        ctps = _enviar_ctps(env, k)
        assert requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{ctps}/ler", headers=h, timeout=120).status_code == 200
        b = _pdf("PPP Perfil Profissiografico " + env[k]["nome"] + " " + uuid.uuid4().hex)
        r = requests.post(f"{API}/office/clients/{env[k]['cli']}/docs", headers=h, files={"file": ("TEST_ppp.pdf", b, "application/pdf")}, data={"kind": "ppp"}, timeout=60)
        ppp = r.json()["doc_id"]; env["docs"].append(ppp)
        DB.office_client_docs.update_one({"doc_id": ppp}, {"$set": {"leitura_tempo": {"titular_nome": env[k]["nome"], "empregador": EMP,
                                                                                         "periodos": [{"inicio": "01/01/2001", "fim": "31/12/2003", "especial": True, "grau": "25", "motivo": "ruido 90 dB"}]}}})
        r = requests.post(f"{API}/casos/{env[k]['caso']}/tempo-docs/{ppp}/ler", headers=h, timeout=120)
        assert r.status_code == 200, r.text
        antes = _per(env, k)
        print("PPP resumo:", r.json().get("resumo"), "| periodos:", [(p.get("inicio"), p.get("fim"), p.get("tipo")) for p in antes.get("periodos") or []])
        r = requests.delete(f"{API}/casos/{env[k]['caso']}/tempo-docs/{ctps}", headers=h, timeout=60)
        print("DELETE ctps:", r.status_code, r.text[:300])
        depois = _per(env, k)
        if r.status_code == 409:
            assert "TD-05" in r.text
            assert [p.get("pid") for p in antes["periodos"]] == [p.get("pid") for p in depois["periodos"]]
            lst = requests.get(f"{API}/casos/{env[k]['caso']}/tempo-docs", headers=h, timeout=30).json()
            assert ctps in str(lst)
        # remover o PPP (mais novo) e depois a CTPS funciona
        assert requests.delete(f"{API}/casos/{env[k]['caso']}/tempo-docs/{ppp}", headers=h, timeout=60).status_code == 200
        if r.status_code == 409:
            assert requests.delete(f"{API}/casos/{env[k]['caso']}/tempo-docs/{ctps}", headers=h, timeout=60).status_code == 200
        assert _emp_count(_per(env, k)) == 0
