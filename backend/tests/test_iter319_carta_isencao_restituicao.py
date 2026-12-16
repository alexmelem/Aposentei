"""Iter319: carta ao cliente (PDF), isenção de IR lendo todos os informes, retestes do iter318 (restituição-teto, sugerir, SC-10).
Pré: python tests/ui_setup_iter317.py (consumidor TEST_ novo em /tmp/ui317.json). Rode com -n 0, na ordem.
Limpa sozinho os documentos/pedidos que cria (por id). Depois: python tests/ui_setup_iter317.py limpar"""
import io
import json
import os
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from pypdf import PdfReader
from reportlab.pdfgen import canvas

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "isencao-ir-doenca-grave"
CRIADOS = {"docs": [], "pedido": None}


@pytest.fixture(scope="module")
def s():
    if not os.path.exists("/tmp/ui317.json"):
        pytest.skip("rode ui_setup_iter317.py")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui317.json'))['token']}"})
    yield x
    uid = json.load(open('/tmp/ui317.json'))['user_id']
    if CRIADOS["docs"]:
        db.documents.delete_many({"user_id": uid, "doc_id": {"$in": CRIADOS["docs"]}})
    if CRIADOS["pedido"]:
        db.servico_pedidos.delete_one({"_id": CRIADOS["pedido"]})
    for c in ("motor_autos", "motor_resultados", "consultas", "motor_leituras", "audit_log", "ilim_pf_usos"):
        db[c].delete_many({"user_id": uid})


def _cenario(s, nasc, periodos, lotes, sexo="M"):
    assert s.put(f"{U}/periodos", json={"sexo": sexo, "nascimento": nasc, "periodos": periodos}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    for lo in lotes:
        r = s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, **lo}, timeout=60)
        assert r.status_code == 200, r.text
    assert s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}, timeout=60).status_code == 200
    return s.get(f"{U}/salarios", timeout=60).json()


P1 = lambda ini, fim: [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa"}]
L1 = lambda de, ate, v=3000: [{"de": de, "ate": ate, "valor": v, "empresa": "TEST_Alfa", "vinculo": "p1"}]


def _carta_txt(s):
    r = s.post(f"{U}/salarios/carta-link", timeout=60)
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    assert url.startswith("/api/salarios/carta/")
    p = requests.get(f"{BASE}{url}", timeout=60)
    assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
    return " ".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages)


# Carta: quem já cumpre vê a melhor regra, valor e data
def test_carta_cumpre(s):
    j = _cenario(s, "1958-03-01", P1("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"))
    melhor = [x for x in j["beneficios"]["itens"] if x.get("melhor")][0]
    t = _carta_txt(s)
    print(t[:1500])
    assert "SUA APOSENTADORIA" in t.upper() and "você já pode se" in t
    assert melhor["regra"].split(" (")[0][:20] in t.replace("\n", " ")
    assert "MELHOR DATA DO PEDIDO" in t.upper()


# Carta: quem não cumpre vê a primeira data
def test_carta_nao_cumpre(s):
    j = _cenario(s, "1963-06-01", P1("1990-01-01", "2026-11-30"), L1("07/1994", "11/2026"))
    prim = j["beneficios"]["melhor_data"]["primeira"]
    t = _carta_txt(s).replace("\n", " ")
    print(t[:1200])
    assert "ainda não cumpre" in t and prim["mes"] in t


# Carta: nada cumprido em 5 anos
def test_carta_nada_em_5_anos(s):
    _cenario(s, "1990-01-01", P1("2015-01-01", "2026-11-30"), L1("01/2015", "11/2026"))
    t = _carta_txt(s).replace("\n", " ")
    assert "próximos 5 anos" in t


def test_carta_link_invalido_e_sem_auth():
    r = requests.get(f"{BASE}/api/salarios/carta/xyz.invalido", timeout=30)
    assert r.status_code == 401 and r.json()["detail"]["codigo"] == "SC-05"
    assert requests.post(f"{BASE}/api/casos/meu-caso/salarios/carta-link", timeout=30).status_code == 401


def test_carta_ticket_do_pdf_nao_vale(s):
    u = s.post(f"{U}/salarios/relatorio-link", timeout=60).json()["url"]
    t = u.rsplit("/", 1)[1]
    assert requests.get(f"{BASE}/api/salarios/carta/{t}", timeout=30).status_code == 401


# Restituição: 2º vínculo só em 3 meses recentes => só essas linhas, cada uma com vínculo
def test_restituicao_so_competencias_com_2_vinculos(s):
    hoje = date.today()
    ms = [((hoje.year * 12 + hoje.month - 1 - k) // 12, (hoje.year * 12 + hoje.month - 1 - k) % 12 + 1) for k in (4, 3, 2)]
    de, ate = f"{ms[0][1]:02d}/{ms[0][0]}", f"{ms[2][1]:02d}/{ms[2][0]}"
    per = [{"pid": "p1", "inicio": "2010-01-01", "fim": f"{ms[2][0]}-{ms[2][1]:02d}-28", "empresa": "TEST_Alfa"},
           {"pid": "p2", "inicio": f"{ms[0][0]}-{ms[0][1]:02d}-01", "fim": f"{ms[2][0]}-{ms[2][1]:02d}-28", "empresa": "TEST_Beta"}]
    _cenario(s, "1970-01-01", per, [{"de": "01/2012", "ate": ate, "valor": 7000, "empresa": "TEST_Alfa", "vinculo": "p1"},
                                    {"de": de, "ate": ate, "valor": 3000, "empresa": "TEST_Beta", "vinculo": "p2"}])
    j = s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "meu-caso"}, timeout=60).json()
    comps = {x["competencia"] for x in j["linhas"]}
    print(len(j["linhas"]), comps)
    assert comps == {f"{m:02d}/{y}" for y, m in ms} and len(j["linhas"]) == 6
    assert {x["vinculo"] for x in j["linhas"]} == {"TEST_Alfa", "TEST_Beta"}


# Restituição: competências com 2 vínculos há mais de 60 meses não entram
def test_restituicao_fora_de_60_meses(s):
    per = [{"pid": "p1", "inicio": "2010-01-01", "fim": "2026-11-30", "empresa": "TEST_Alfa"}, {"pid": "p2", "inicio": "2015-01-01", "fim": "2015-06-30", "empresa": "TEST_Beta"}]
    _cenario(s, "1970-01-01", per, [{"de": "01/2012", "ate": "11/2026", "valor": 7000, "empresa": "TEST_Alfa", "vinculo": "p1"},
                                    {"de": "01/2015", "ate": "06/2015", "valor": 3000, "empresa": "TEST_Beta", "vinculo": "p2"}])
    j = s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "meu-caso"}, timeout=60).json()
    assert j["linhas"] == []


# sugerir: nascimento e sexo já preenchidos não são trocados
def test_sugerir_nao_troca_nascimento_sexo(s):
    _cenario(s, "1958-01-01", P1("1973-12-16", "2005-12-16"), L1("07/1994", "12/2005"))
    v = s.post(f"{BASE}/api/motores/requerimento-beneficio/sugerir", json={"dados": {"nascimento": "02/02/1960", "sexo": "f"}, "caso_id": "meu-caso"}, timeout=60).json()["valores"]
    assert "nascimento" not in v and "sexo" not in v
    v2 = s.post(f"{BASE}/api/motores/requerimento-beneficio/sugerir", json={"dados": {"nascimento": " ", "sexo": ""}, "caso_id": "meu-caso"}, timeout=60).json()["valores"]
    assert v2.get("nascimento") == "01/01/1958" and v2.get("sexo") == "m"


# SC-10: nascimento do cônjuge inexistente ou futuro
@pytest.mark.parametrize("nasc", ["2020-02-31", "2099-01-01", "2023-13-01"])
def test_sc10(s, nasc):
    r = s.put(f"{U}/salarios/dib", json={"dib": "", "conjuge_nascimento": nasc, "uniao_anos": 3}, timeout=60)
    assert r.status_code == 422 and "SC-10" in r.text, r.text


# Melhor data: nada cumprido => sem melhor e série toda vazia; nota cita o fim do período
def test_melhor_data_nada_cumprido(s):
    j = _cenario(s, "1990-01-01", P1("2015-01-01", "2026-11-30"), L1("01/2015", "11/2026"))
    md = j["beneficios"].get("melhor_data")
    print({k: v for k, v in (md or {}).items() if k != "serie"})
    assert md is None or (not md.get("melhor") and all(x["valor"] is None for x in md["serie"]))


def test_melhor_data_nota_fim(s):
    j = _cenario(s, "1958-03-01", P1("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"))
    md = j["beneficios"]["melhor_data"]
    print(md["nota"], md.get("fim_simulacao"))
    assert md.get("fim_simulacao") and md["fim_simulacao"] in md["nota"]


# Isenção IR: autopreenchimento lê todos os informes (até 5) + declarações
def _pdf(txt):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i, ln in enumerate(txt.split("\n")):
        c.drawString(40, 800 - 16 * i, ln)
    c.save()
    return b.getvalue()


def _up(s, kind, nome, txt):
    r = s.post(f"{BASE}/api/upload", files={"file": (nome, _pdf(txt), "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code == 200, r.text
    CRIADOS["docs"].append(r.json()["doc_id"])


INF = ("COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE - ANO-CALENDARIO {a}\nFonte pagadora: INSTITUTO NACIONAL DO SEGURO SOCIAL - CNPJ 29.979.036/0001-40\n"
       "Beneficiario: TEST_ Salarios Iter317\n3. Rendimentos tributaveis: aposentadoria R$ {r}\n5. Imposto sobre a renda retido na fonte: R$ {i}\n13o salario: R$ 4.000,00  IR 13o: R$ 150,00")


def test_isencao_auto_usa_todos_informes(s):
    uid = json.load(open('/tmp/ui317.json'))['user_id']
    CRIADOS["pedido"] = db.servico_pedidos.insert_one({"user_id": uid, "slug": SLUG, "status": "pago", "nome": "TEST_iter319"}).inserted_id
    _up(s, "informe_rendimentos", "TEST_informe_2023.pdf", INF.format(a=2023, r="48.000,00", i="3.210,55"))
    _up(s, "informe_rendimentos", "TEST_informe_2024.pdf", INF.format(a=2024, r="52.000,00", i="3.987,10"))
    _up(s, "laudo", "TEST_laudo.pdf", "LAUDO MEDICO PERICIAL\nPaciente: TEST_ Salarios Iter317\nDiagnostico: neoplasia maligna (CID C50) em 10/03/2022\nData do laudo: 15/04/2022")
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", timeout=180)
    print(r.status_code, json.dumps(r.json(), ensure_ascii=False)[:1500])
    assert r.status_code == 200, r.text
    j = r.json()
    if j.get("erro"):
        pytest.fail(f"leitura falhou: {j}")
    assert {"TEST_informe_2023.pdf", "TEST_informe_2024.pdf", "TEST_laudo.pdf"} <= set(j["usados"])
    anos = {str(x.get("ano")) for x in (j["dados"].get("linhas") or [])}
    print("anos lidos:", anos, j["dados"].get("linhas"))
    assert {"2023", "2024"} <= anos


def test_isencao_auto_mesmos_docs_reaproveita(s):
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", timeout=60)
    assert r.status_code == 200 and "TEST_informe_2023.pdf" in r.json()["usados"]


# 5 informes + 2 declarações + laudo = 8 arquivos: a leitura aceita no máximo 6
def test_isencao_auto_muitos_documentos(s):
    for a in (2019, 2020, 2021, 2022):
        _up(s, "informe_rendimentos", f"TEST_informe_{a}.pdf", INF.format(a=a, r="40.000,00", i="2.000,00"))
    for a in (2023, 2024):
        _up(s, "declaracao_ir", f"TEST_declaracao_{a}.pdf", f"DECLARACAO DE AJUSTE ANUAL - EXERCICIO {a + 1} ANO-CALENDARIO {a}\nRendimentos tributaveis: R$ 50.000,00")
    r = s.post(f"{BASE}/api/motores/{SLUG}/auto", timeout=180)
    j = r.json()
    print(r.status_code, json.dumps(j, ensure_ascii=False)[:800])
    assert r.status_code == 200 and not j.get("erro"), f"com 8 documentos a leitura falha (limite de 6 em _motor_ler): {j}"
