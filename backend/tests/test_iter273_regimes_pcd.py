# Iter273: Comparar regimes (INSS sem CTC x com CTC x servidor), perfil sexo/deficiência na conferência (LC 142/2013),
# efeito_ctc/ativo nos vínculos de regime próprio, /tempo com fonte ctc + pendência, PDF da simulação (comparação, abaixo do mínimo, agrupamento).
# Usuário TEST_ criado direto no Mongo (JWT); tudo apagado por id no fim. Rode serial: pytest -n 0 -p no:randomly
import io
import os
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


def now():
    return datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def ctx():
    uid = "TEST_u273_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It273", "role": "user", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now()})
    pid = "TEST_ped273_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now(), "created_at": now()})
    cid = "TEST_cf273_" + uuid.uuid4().hex[:8]
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "docs": [], "created_at": now(),
                               "result": {"beneficio": "Aposentadoria", "itens": [{"requisito": "Tempo", "situacao": "Cumprido", "detalhe": "TEST_"}], "sintese": "TEST_", "conclusao": "TEST_"}})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    d = {"uid": uid, "pid": pid, "cid": cid, "tok": tok, "s": s, "docs": [], "rels": []}
    yield d
    for did in d["docs"]:
        s.delete(f"{API}/documents/{did}", timeout=30)
    db.documents.delete_many({"doc_id": {"$in": d["docs"]}, "user_id": uid})
    db.relatorios.delete_many({"rel_id": {"$in": d["rels"]}, "user_id": uid})
    db.users.delete_one({"user_id": uid})
    db.servico_pedidos.delete_one({"pedido_id": pid})
    db.conferences.delete_one({"conf_id": cid})
    db.simulacoes.delete_one({"user_id": uid})
    db.ilim_pf_usos.delete_many({"user_id": uid})


def _sim_body(lei, sexo="M"):
    t = lei["tempo"]["com_carteira"]
    return {"sexo": lei.get("sexo") or sexo, "nascimento": (lei.get("nascimento") or "1965-01-01")[:10], "tc_anos": t["tc"] // 12, "tc_meses": t["tc"] % 12,
            "tc_ec_anos": t["tc_ec"] // 12, "tc_ec_meses": t["tc_ec"] % 12, "continua": True, "media_centavos": lei["tempo"].get("media_centavos") or 300000, "categoria": "geral"}


def _nomes(o):
    return [x.get("regra") or "" for x in o.get("regras_analise") or []]


class TestFlow:
    """Fluxo completo, em ordem"""

    def test_01_upload_cnis(self, ctx):
        with open("/tmp/cnis.pdf", "rb") as f:
            r = ctx["s"].post(f"{API}/upload", files={"file": ("TEST_cnis.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=90)
        assert r.status_code == 200, r.text
        ctx["docs"].append(r.json()["doc_id"])

    def test_02_regras_falta_perfil(self, ctx):
        r = ctx["s"].get(f"{API}/conference/{ctx['cid']}/regras", timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        print("regras sem perfil:", {k: v for k, v in o.items() if v is not None})
        assert o.get("falta_deficiencia") is True, o
        assert o.get("falta_sexo") is True, o

    def test_03_sexo_def_sem_desde_422(self, ctx):
        r = ctx["s"].post(f"{API}/conference/{ctx['cid']}/sexo", json={"sexo": "M", "deficiencia": True}, timeout=60)
        assert r.status_code == 422, r.text
        assert "CF-21" in r.text

    def test_04_sexo_def_formato_invalido_422(self, ctx):
        r = ctx["s"].post(f"{API}/conference/{ctx['cid']}/sexo", json={"sexo": "M", "deficiencia": True, "deficiencia_desde": "13/2005"}, timeout=60)
        assert r.status_code == 422

    def test_05_sexo_pcd_moderada(self, ctx):
        r = ctx["s"].post(f"{API}/conference/{ctx['cid']}/sexo", json={"sexo": "M", "deficiencia": True, "deficiencia_desde": "03/2005", "grau": "moderada"}, timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        nomes = _nomes(o)
        print("regras pcd:", nomes, o.get("subtitulo"))
        assert not o.get("falta_sexo") and not o.get("falta_deficiencia"), o
        assert any("deficiência" in n.lower() for n in nomes), nomes
        u = db.users.find_one({"user_id": ctx["uid"]}, {"_id": 0, "sexo": 1, "deficiencia": 1})
        assert u["sexo"] == "M" and u["deficiencia"]["tem"] is True and u["deficiencia"]["desde"] == "03/2005" and u["deficiencia"]["grau"] == "moderada"

    def test_06_sem_deficiencia_regras_gerais(self, ctx):
        r = ctx["s"].post(f"{API}/conference/{ctx['cid']}/sexo", json={"deficiencia": False}, timeout=90)
        assert r.status_code == 200, r.text
        nomes = _nomes(r.json())
        print("regras gerais:", nomes)
        assert nomes and not any("deficiência" in n.lower() for n in nomes), nomes

    def test_07_documentos_fora_inss_efeito(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor/documentos", timeout=240)
        assert r.status_code == 200, r.text
        o = r.json()
        ctx["lei"] = o
        fora = o.get("fora_do_inss") or []
        print("fora_do_inss:", [(f.get("vinculo"), f.get("ativo"), f.get("meses"), f.get("aproveitaveis"), f.get("fim")) for f in fora])
        print("abaixo_minimo:", {k: v for k, v in (o.get("abaixo_minimo") or {}).items() if k != "itens"})
        assert fora and all(f.get("efeito_ctc") for f in fora), fora
        assert any(f.get("ativo") is True for f in fora), fora

    def test_08_simulacao_comparar_regimes(self, ctx):
        r = ctx["s"].post(f"{API}/simulacao/consumidor", json=_sim_body(ctx["lei"]), timeout=60)
        assert r.status_code == 200, r.text
        o = r.json()
        ctx["sim"] = o
        cr = o.get("comparar_regimes")
        assert cr, list(o.keys())
        print("comparar_regimes:", cr)
        print("ctc keys:", list((o.get("ctc") or {}).keys()), "alerta:", (o.get("ctc") or {}).get("alerta_reduz"))
        assert [c["regime"] for c in cr["colunas"]] == ["INSS sem a CTC", "INSS com a CTC", "Servidor (regime próprio)"]
        assert cr["melhor"] in [c["regime"] for c in cr["colunas"]]
        assert isinstance(cr["avisos"], list) and cr["avisos"]

    def test_09_ctc_alerta_reduz(self, ctx):
        c = ctx["sim"].get("ctc") or {}
        print("melhor_hoje_sem", c.get("melhor_hoje_sem"), "melhor_hoje_com", c.get("melhor_hoje_com"))
        assert c.get("alerta_reduz"), c.keys()

    def test_10_tempo_fonte_ctc_e_pendencia(self, ctx):
        lei = ctx["lei"]
        vs = [{k: v.get(k) for k in ("empregador", "inicio", "fim", "ultima", "fonte")} for v in lei["vinculos"]]
        base = requests.Session()
        base.headers.update(ctx["s"].headers)
        r0 = ctx["s"].post(f"{API}/simulacao/consumidor/tempo", json={"vinculos": vs}, timeout=60)
        assert r0.status_code == 200, r0.text[:400]
        vs2 = vs + [{"empregador": "TEST_ CTC Prefeitura", "inicio": "1980-01-01", "fim": "1980-12-31", "ultima": None, "fonte": "ctc"}]
        r = ctx["s"].post(f"{API}/simulacao/consumidor/tempo", json={"vinculos": vs2}, timeout=60)
        assert r.status_code == 200, r.text[:400]
        p = lei["tempo"].get("pendencia") or {}
        print("tempo sem/ com ctc:", r0.json(), r.json(), "pendencia", p, "com_carteira lido", lei["tempo"]["com_carteira"])
        assert r.json()["tc"] == r0.json()["tc"] + 12
        if p.get("meses"):
            leit = db.simulacoes.find_one({"user_id": ctx["uid"]}, {"_id": 0, "leitura.tempo.pendencia": 1})
            assert (leit["leitura"]["tempo"].get("pendencia") or {}).get("competencias") == p["competencias"]
            assert r0.json()["tc"] <= p["tc_depois"] or r0.json()["tc"] < p["tc_antes"], (r0.json(), p)

    def test_11_relatorio_pdf(self, ctx):
        # restaura a leitura original (sem o vínculo TEST_ da CTC) para o relatório
        rr = ctx["s"].post(f"{API}/simulacao/consumidor/documentos", timeout=240)
        assert rr.status_code == 200
        rs = ctx["s"].post(f"{API}/simulacao/consumidor", json=_sim_body(rr.json()), timeout=60)
        assert rs.status_code == 200
        r = ctx["s"].post(f"{API}/relatorio", json={"titulo": "TEST_ Simulação", "servico": "simulacao", "linhas": ["TEST_ linha"]}, timeout=30)
        assert r.status_code == 200, r.text
        rid = r.json()["rel_id"]
        ctx["rels"].append(rid)
        p = requests.get(f"{API}/relatorio/{rid}/pdf", params={"token": ctx["tok"]}, timeout=120)
        assert p.status_code == 200, p.text[:300]
        from pypdf import PdfReader
        txt = " ".join(" ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages).split())
        ctx["pdf_txt"] = txt
        faltam = [k for k in ("Comparação de regimes", "abaixo do mínimo", "Agrupamento em") if k not in txt]
        print("pdf len", len(txt), "faltam", faltam)
        assert not faltam, txt[:2000]

    def test_12_relatorio_pdf_com_dados(self, ctx):
        """Como o app envia: dados {entrada, resultado} junto do relatório."""
        sim = db.simulacoes.find_one({"user_id": ctx["uid"]}, {"_id": 0, "entrada": 1, "resultado": 1})
        r = ctx["s"].post(f"{API}/relatorio", json={"titulo": "TEST_ Simulação 2", "servico": "simulacao", "linhas": ["TEST_"],
                                                   "dados": {"entrada": sim["entrada"], "resultado": sim["resultado"]}}, timeout=30)
        assert r.status_code == 200
        rid = r.json()["rel_id"]
        ctx["rels"].append(rid)
        p = requests.get(f"{API}/relatorio/{rid}/pdf", params={"token": ctx["tok"]}, timeout=120)
        assert p.status_code == 200
        from pypdf import PdfReader
        txt = " ".join(" ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages).split())
        faltam = [k for k in ("Comparação de regimes", "abaixo do mínimo", "Agrupamento em") if k not in txt]
        print("pdf(dados) faltam", faltam)
        assert not faltam

    def test_13_regras_depois_da_simulacao_pcd(self, ctx):
        """Com simulação salva, o perfil PcD continua valendo na conferência."""
        r = ctx["s"].post(f"{API}/conference/{ctx['cid']}/sexo", json={"sexo": "M", "deficiencia": True, "deficiencia_desde": "03/2005", "grau": "grave"}, timeout=90)
        assert r.status_code == 200, r.text
        nomes = _nomes(r.json())
        print("regras pcd pós-sim:", nomes)
        assert any("deficiência" in n.lower() for n in nomes), nomes
