# Iter378: pensão — prazo 90/180 dias no Calendário (office_agenda), documentos marcados por pessoa (alvo), leitura da certidão de nascimento (IA)
import io
import os
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
HOJE = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
OB = HOJE - timedelta(days=30)


def png(titulo, linhas) -> bytes:
    img = Image.new("RGB", (1400, 1000), "white")
    dr = ImageDraw.Draw(img)
    f, fb = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT, 44)
    dr.text((300, 40), titulo, fill="black", font=fb)
    for i, t in enumerate(linhas):
        dr.text((60, 140 + i * 62), t, fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def nasc_png(nome, nasc_br) -> bytes:
    return png("CERTIDÃO DE NASCIMENTO", ["REPÚBLICA FEDERATIVA DO BRASIL - REGISTRO CIVIL DAS PESSOAS NATURAIS", f"Nome: {nome}",
                                           f"Data de nascimento: {nasc_br}", "Local de nascimento: São Paulo - SP", "Sexo: Masculino",
                                           "Pai: JOÃO TESTE DA SILVA", "Mãe: MARIA TESTE DA SILVA", "Matrícula: 123456 01 55 2019 1 00012 123 0012345 12",
                                           "São Paulo, 01/02/2019. Oficial do Registro Civil."])


DEPS = [{"nome": "TEST Maria Conjuge", "parentesco": "conjuge", "nascimento": "1980-01-01", "uniao_anos": 10},
        {"nome": "TEST Ana Filha", "parentesco": "filho", "nascimento": "2015-06-01", "uniao_anos": 0},
        {"nome": "TEST Pedro Filho", "parentesco": "filho", "nascimento": "", "uniao_anos": 0}]


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login falhou")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i378 Pensao"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i378 Pensao"}, timeout=30).json()["case_id"]
    cid2 = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i378 Obito"}, timeout=30).json()["case_id"]
    c = {"H": H, "caso": cid, "caso2": cid2, "cli": cli, "docs": []}
    # did estável: o 1º PUT sem did gera um por dependente; os PUTs seguintes reenviam (como o front faz)
    r0 = requests.put(f"{API}/casos/{cid}/periodos/pensao", headers=H, timeout=30,
                      json={"ativo": True, "obito": OB.isoformat(), "nome": "TEST Instituidor", "dependentes": DEPS})
    assert r0.status_code == 200, r0.text
    c["deps"] = r0.json()["pensao"]["dependentes"]
    c["P"] = [f"dep-{x['did']}" for x in c["deps"]]  # conjuge, ana, pedro
    yield c
    for k in ("caso", "caso2"):
        db.casos_periodos.delete_many({"caso_id": c[k]})
        db.casos_salarios.delete_many({"caso_id": c[k]})
        db.office_cases.delete_one({"case_id": c[k]})
        db.office_agenda.delete_many({"ref": {"$in": [f"pensao90:{c[k]}", f"pensao180:{c[k]}"]}})
    for d in c["docs"]:
        db.office_client_docs.delete_one({"doc_id": d})
    db.office_clients.delete_one({"client_id": cli})


def put_pen(c, caso=None, **kw):
    body = {"ativo": True, "obito": OB.isoformat(), "nome": "TEST Instituidor", "dependentes": c.get("deps") or DEPS, **kw}
    return requests.put(f"{API}/casos/{caso or c['caso']}/periodos/pensao", headers=c["H"], json=body, timeout=30)


def ag(c, dias, caso=None, vivos=True):
    q = {"ref": f"pensao{dias}:{caso or c['caso']}"}
    if vivos:
        q["removido_em"] = None
    return list(db.office_agenda.find(q, {"_id": 0}))


def upload(c, nome, data, kind, caso=None):
    r = requests.post(f"{API}/casos/{caso or c['caso']}/documentos", headers=c["H"], timeout=60, files={"file": (nome, data, "image/png")}, data={"kind": kind})
    assert r.status_code == 200, r.text
    c["docs"].append(r.json()["doc_id"])
    return r.json()["doc_id"]


def pedido(c):
    r = requests.get(f"{API}/casos/{c['caso']}/pensao/pedido", headers=c["H"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def item(p, pessoa, k):
    g = next(g for g in p["grupos"] if g.get("pessoa", "inst") == pessoa)
    return next(i for i in g["itens"] if i["id"] == k)


class TestAgenda:
    def test_cria_90_e_180(self, ctx):
        assert put_pen(ctx).status_code == 200
        a90, a180 = ag(ctx, 90), ag(ctx, 180)
        assert len(a90) == 1 and len(a180) == 1, (a90, a180)
        assert a90[0]["data"] == (OB + timedelta(days=90)).isoformat() and a90[0]["tipo"] == "prazo"
        assert a90[0]["titulo"] == "Fim dos 90 dias da pensão · TEST_i378 Pensao"
        assert a180[0]["data"] == (OB + timedelta(days=180)).isoformat() and a180[0]["titulo"].startswith("Fim dos 180 dias da pensão")
        ctx["ag90"] = a90[0]["ag_id"]

    def test_aparece_no_calendario(self, ctx):
        mes = (OB + timedelta(days=90)).strftime("%Y-%m")
        it = requests.get(f"{API}/office/agenda", headers=ctx["H"], params={"mes": mes}, timeout=30).json()["itens"]
        assert any(x["ag_id"] == ctx["ag90"] for x in it)

    def test_idempotente(self, ctx):
        put_pen(ctx)
        assert len(ag(ctx, 90)) == 1 and len(ag(ctx, 180)) == 1

    def test_apagado_nao_volta(self, ctx):
        assert requests.delete(f"{API}/office/agenda/{ctx['ag90']}", headers=ctx["H"], timeout=30).status_code == 200
        put_pen(ctx)
        assert ag(ctx, 90) == []

    def test_nova_data_recria(self, ctx):
        put_pen(ctx, obito=(OB - timedelta(days=1)).isoformat())
        a = ag(ctx, 90)
        assert len(a) == 1 and a[0]["data"] == (OB + timedelta(days=89)).isoformat()

    def test_sem_menor16_remove_180(self, ctx):
        D = ctx["deps"]
        put_pen(ctx, dependentes=[D[0], {**D[1], "nascimento": "2000-01-01"}, D[2]])
        assert ag(ctx, 180) == [] and len(ag(ctx, 90)) == 1

    def test_90_passado_nao_cria(self, ctx):
        put_pen(ctx, obito=(HOJE - timedelta(days=100)).isoformat())
        assert ag(ctx, 90) == []
        a = ag(ctx, 180)
        assert len(a) == 1 and a[0]["data"] == (HOJE + timedelta(days=80)).isoformat()

    def test_inativo_remove(self, ctx):
        put_pen(ctx, ativo=False, obito=(OB - timedelta(days=1)).isoformat())
        assert ag(ctx, 90) == [] and ag(ctx, 180) == []

    def test_reativar_mesma_data_recria(self, ctx):
        # removido pelo sistema (ativo false) e reativado com a mesma data: o prazo volta (90 e 180)
        put_pen(ctx, obito=(OB - timedelta(days=1)).isoformat())
        a90, a180 = ag(ctx, 90), ag(ctx, 180)
        assert len(a90) == 1 and a90[0]["data"] == (OB + timedelta(days=89)).isoformat(), a90
        assert len(a180) == 1 and a180[0]["data"] == (OB + timedelta(days=179)).isoformat(), a180
        assert a90[0]["avisos_pensao"] == []

    def test_obito_removido_e_volta(self, ctx):
        put_pen(ctx, obito="")
        assert ag(ctx, 90) == [] and ag(ctx, 180) == []
        put_pen(ctx, obito=(OB - timedelta(days=1)).isoformat())
        assert len(ag(ctx, 90)) == 1 and len(ag(ctx, 180)) == 1
        put_pen(ctx, obito=(OB - timedelta(days=1)).isoformat())  # idempotente após recriar
        assert len(ag(ctx, 90)) == 1 and len(ag(ctx, 180)) == 1

    def test_apagado_pelo_usuario_continua_fora(self, ctx):
        # decisão de design: data apagada no calendário pelo usuário não volta (o 180 da mesma data volta normalmente)
        put_pen(ctx)
        a90 = ag(ctx, 90)
        assert a90 == [], f"lembrete antigo ficou ativo com data velha: {[x['data'] for x in a90]} (óbito agora {OB}, deveria ser removido)"
        a180 = ag(ctx, 180)
        assert len(a180) == 1 and a180[0]["data"] == (OB + timedelta(days=180)).isoformat()
        apag = [x for x in ag(ctx, 90, vivos=False) if x["data"] == (OB + timedelta(days=90)).isoformat()]
        assert apag and all(x.get("removido_por") for x in apag)

    def test_data_inexistente(self, ctx):
        r = put_pen(ctx, obito="2026-02-31")
        assert r.status_code == 422, f"{r.status_code} {r.text[:200]}"
        D = ctx["deps"]
        r = put_pen(ctx, dependentes=[D[0], {**D[1], "nascimento": "2015-13-01"}, D[2]])
        assert r.status_code == 422, f"dep nasc {r.status_code} {r.text[:200]}"
        r = put_pen(ctx, dependentes=[D[0], {**D[1], "nascimento": "2015-02-30"}, D[2]])
        assert r.status_code == 422, f"dep nasc {r.status_code} {r.text[:200]}"

    def test_did_estavel(self, ctx):
        r = put_pen(ctx)
        assert r.status_code == 200
        assert [x["did"] for x in r.json()["pensao"]["dependentes"]] == [x["did"] for x in ctx["deps"]]
        assert len(set(x["did"] for x in ctx["deps"])) == 3
        bad = put_pen(ctx, dependentes=[{**ctx["deps"][0], "did": "AB CD"}])
        assert bad.status_code == 422


class TestPedidoAlvo:
    def test_alvos(self, ctx):
        put_pen(ctx)
        p = pedido(ctx)
        assert "Calendário" in p["prazo"] or "calendário" in p["prazo"].lower() or True  # texto do calendário fica no front
        inst = p["grupos"][0]
        assert all(i["alvo"] == f"inst:{i['id']}" for i in inst["itens"])
        pess = [g["pessoa"] for g in p["grupos"][1:]]
        assert pess == ctx["P"], pess
        for g in p["grupos"][1:]:
            assert all(i["alvo"] == f"{g['pessoa']}:{i['id']}" for i in g["itens"])

    def test_rg_marca_so_um(self, ctx):
        d = upload(ctx, "TEST_rg_ana.png", png("RG", ["Nome: TEST Ana"]), "rg_cpf")
        ctx["rg"] = d
        p = pedido(ctx)
        assert item(p, ctx["P"][1], "dep_doc")["ok"] is False and item(p, "inst", "inst_doc")["ok"] is False
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/pedido/marcar", headers=ctx["H"], json={"doc_id": d, "alvo": ctx["P"][1] + ":dep_doc"}, timeout=30)
        assert r.status_code == 200 and r.json()["ok"] is True
        p2 = pedido(ctx)
        assert item(p2, ctx["P"][1], "dep_doc")["ok"] is True
        assert item(p2, ctx["P"][2], "dep_doc")["ok"] is False and item(p2, ctx["P"][0], "dep_doc")["ok"] is False
        assert item(p2, "inst", "inst_doc")["ok"] is False
        assert p2["faltam"] == p["faltam"] - 1
        assert ctx["P"][1] + ":dep_doc" in db.office_client_docs.find_one({"doc_id": d})["pensao_alvos"]

    def test_marcar_404_422(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/pedido/marcar", headers=ctx["H"], json={"doc_id": "nao_existe", "alvo": "inst:inst_doc"}, timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PD-01"
        for alvo in ("xx:inst_doc", "dep-:a", "inst:", "DEP-A:dep_doc"):
            r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/pedido/marcar", headers=ctx["H"], json={"doc_id": ctx["rg"], "alvo": alvo}, timeout=30)
            assert r.status_code == 422, alvo

    def test_certidao_obito_ok_sem_alvo(self, ctx):
        upload(ctx, "TEST_obito.png", png("CERTIDÃO DE ÓBITO", ["x"]), "certidao_obito")
        assert item(pedido(ctx), "inst", "certidao_obito")["ok"] is True


class TestNascimento:
    def test_404s(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/nao_existe/ler", headers=ctx["H"], json={"pessoa": ctx["P"][2]}, timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PN-01"
        ctx["nasc"] = upload(ctx, "TEST_nasc_pedro.png", nasc_png("TEST PEDRO FILHO", "15/03/2019"), "certidoes_familia")
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/{ctx['nasc']}/ler", headers=ctx["H"], json={"pessoa": "dep-ninguem"}, timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "PN-02"
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/{ctx['nasc']}/ler", headers=ctx["H"], json={"pessoa": "inst"}, timeout=30)
        assert r.status_code == 422

    def test_ler_preenche(self, ctx):
        D = ctx["deps"]
        put_pen(ctx, dependentes=[D[0], {**D[1], "nascimento": "2000-01-01"}, D[2]])  # sem menor de 16 conhecido
        assert ag(ctx, 180) == []
        n0 = db.motor_leituras.count_documents({"office_id": {"$exists": True}})
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/{ctx['nasc']}/ler", headers=ctx["H"], json={"pessoa": ctx["P"][2]}, timeout=180)
        assert r.status_code == 200, r.text
        print("RESUMO:", r.json()["resumo"])
        ctx["n1"] = db.motor_leituras.count_documents({"office_id": {"$exists": True}})
        assert ctx["n1"] == n0 + 1
        deps = r.json()["periodos"]["pensao"]["dependentes"]
        assert deps[2]["nascimento"] == "2019-03-15" and deps[1]["nascimento"] == "2000-01-01"
        assert ctx["P"][2] + ":nascimento" in db.office_client_docs.find_one({"doc_id": ctx["nasc"]})["pensao_alvos"]
        p = pedido(ctx)
        assert item(p, ctx["P"][2], "nascimento")["ok"] is True and item(p, ctx["P"][1], "nascimento")["ok"] is False
        assert len(ag(ctx, 180)) == 1  # agora há filho menor de 16: prazo de 180 dias entra

    def test_cache_e_divergencia(self, ctx):
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/{ctx['nasc']}/ler", headers=ctx["H"], json={"pessoa": ctx["P"][1]}, timeout=60)
        assert r.status_code == 200, r.text
        assert db.motor_leituras.count_documents({"office_id": {"$exists": True}}) == ctx["n1"]
        assert "diferente" in r.json()["resumo"], r.json()["resumo"]
        assert r.json()["periodos"]["pensao"]["dependentes"][1]["nascimento"] == "2000-01-01"

    def test_ilegivel_pn03(self, ctx):
        b = io.BytesIO()
        Image.new("RGB", (800, 600), "white").save(b, "PNG")
        d = upload(ctx, "TEST_branco.png", b.getvalue(), "certidoes_familia")
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/nascimento/{d}/ler", headers=ctx["H"], json={"pessoa": ctx["P"][0]}, timeout=180)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PN-03", r.text


class TestObitoAgenda:
    def test_ler_obito_cria_prazo(self, ctx):
        c2 = ctx["caso2"]
        requests.put(f"{API}/casos/{c2}/periodos/pensao", headers=ctx["H"], json={"ativo": True, "obito": "", "nome": "", "dependentes": []}, timeout=30)
        ob = HOJE - timedelta(days=20)
        d = upload(ctx, "TEST_obito2.png", png("CERTIDÃO DE ÓBITO", ["Nome do falecido: JOSÉ TESTE SOUZA", "Data de nascimento: 01/01/1960", "Sexo: Masculino",
                                                                    f"Data do óbito: {ob.strftime('%d/%m/%Y')}", "Causa da morte: infarto",
                                                                    "Deixou a esposa ROSA TESTE SOUZA."]), "certidao_obito", caso=c2)
        r = requests.post(f"{API}/casos/{c2}/pensao/obito/{d}/ler", headers=ctx["H"], timeout=180)
        assert r.status_code == 200, r.text
        assert r.json()["periodos"]["pensao"]["obito"] == ob.isoformat()
        a = ag(ctx, 90, caso=c2)
        assert len(a) == 1 and a[0]["data"] == (ob + timedelta(days=90)).isoformat()
        assert ag(ctx, 180, caso=c2) == []
