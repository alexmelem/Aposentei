# Iter407: Área do Funcionário — ponto eletrônico (lado funcionário e empresa), PPP e RPA. Usa seeds ui_setup_iter336_apoio + ui_seed_ponto.
import json
import os
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID = S["owner"]["office_id"]
H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
OWNER, APOIO, OUTRO = H(S["owner"]["token"]), H(S["apoio"]["token"]), H(S["outro"]["token"])
STATE = {}


def _func_token():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
    assert r.status_code == 200, r.text
    d = r.json()
    return d.get("session_token") or d.get("token")


def _envelhecer_batidas():  # só batidas do TEST_ponto_f1: tira o bloqueio de 1 min
    DB.ponto_batidas.update_many({"office_id": OID, "func_id": FID}, {"$set": {"em": datetime.now(timezone.utc) - timedelta(minutes=5)}})
    DB.folha_funcionarios.update_one({"office_id": OID, "func_id": FID}, {"$set": {"ponto_ult": datetime.now(timezone.utc) - timedelta(minutes=5)}})


class TestPontoPppRpa:
    # ---- setup local / jornada (empresa)
    def test_01_local_and_jornada(self):
        STATE["ft"] = H(_func_token())
        r = requests.put(f"{API}/folha/empresas/{EID}/ponto/local", headers=OWNER,
                         json={"lat": -23.55, "lng": -46.63, "raio_m": 200, "endereco": "TEST_Rua A, 1", "tolerancia_min": 10})
        assert r.status_code == 200 and r.json()["ponto"]["raio_m"] == 200, r.text
        r = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                         json={"entrada": "08:00", "saida": "17:00", "intervalo": 60, "dias": [0, 1, 2, 3, 4]})
        assert r.status_code == 200 and r.json()["minutos_dia"] == 480, r.text
        bad = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                           json={"entrada": "17:00", "saida": "08:00", "intervalo": 60, "dias": [0]})
        assert bad.status_code == 422
        bad = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                           json={"entrada": "08:00", "saida": "17:00", "intervalo": 60, "dias": [9]})
        assert bad.status_code == 422

    # ---- batida (funcionário)
    def test_02_selfie_required(self):
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], data={"lat": -23.55, "lng": -46.63, "precisao": 10})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-02", r.text

    def test_03_bater_with_selfie_then_429(self):
        _envelhecer_batidas()
        jpg = b"\xff\xd8\xff\xe0" + b"0" * 2000
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], data={"lat": -23.55, "lng": -46.63, "precisao": 10},
                          files={"selfie": ("s.jpg", jpg, "image/jpeg")})
        assert r.status_code == 200, r.text
        b = r.json()
        assert b["nsr"] >= 1 and b["tipo"] == "entrada" and b["fora_do_local"] is False and len(b["hora"]) == 5 and "selfie" not in b
        STATE["b1"] = b["batida_id"]
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], data={"lat": -23.55, "lng": -46.63},
                          files={"selfie": ("s.jpg", jpg, "image/jpeg")})
        assert r.status_code == 429, r.text

    def test_04_non_image_selfie_rejected(self):
        _envelhecer_batidas()
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], data={"lat": -23.55, "lng": -46.63},
                          files={"selfie": ("s.txt", b"hello", "text/plain")})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-03", r.text

    def test_05_fora_do_local_sequencia(self):  # iter410: selfie sempre obrigatória; tipo segue entrada > saída para almoço
        r = requests.put(f"{API}/folha/empresas/{EID}/ponto/local", headers=OWNER,
                         json={"lat": -23.55, "lng": -46.63, "raio_m": 200, "endereco": "TEST_Rua A, 1", "tolerancia_min": 10})
        assert r.status_code == 200
        _envelhecer_batidas()
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], data={"lat": -23.0, "lng": -46.0, "precisao": 30},
                          files={"selfie": ("s.jpg", b"\xff\xd8\xff\xe0" + b"0" * 2000, "image/jpeg")})
        assert r.status_code == 200, r.text
        b = r.json()
        assert b["tipo"] == "saída para almoço" and b["fora_do_local"] is True and b["distancia_m"] > 200 and b["nsr"] > 1
        STATE["b2"] = b["batida_id"]

    def test_06_meu_ponto_and_comprovante(self):
        mes = datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m")
        STATE["mes"] = mes
        r = requests.get(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], params={"mes": mes})
        assert r.status_code == 200, r.text
        d = r.json()
        assert {"espelho", "batidas", "hoje", "proxima", "banco", "local"} <= set(d) and d["proxima"] == "volta do almoço" and d["banco"] is None and len(d["batidas"]) == 2
        assert d["local"]["configurado"] is True
        assert "lat" not in d["batidas"][0] and "selfie" not in d["batidas"][0]
        assert requests.get(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], params={"mes": "2026-13"}).status_code in (400, 422)
        c = requests.get(f"{API}/portal-funcionario/{FID}/ponto/{STATE['b1']}/comprovante", headers=STATE["ft"])
        assert c.status_code == 200 and c.content[:4] == b"%PDF"
        p = requests.get(f"{API}/portal-funcionario/{FID}/ponto-espelho.pdf", headers=STATE["ft"], params={"mes": mes})
        assert p.status_code == 200 and p.content[:4] == b"%PDF"

    def test_07_other_user_gets_404(self):
        for url in (f"/portal-funcionario/{FID}/ponto?mes=2026-12", f"/portal-funcionario/{FID}/ponto/{STATE['b1']}/comprovante", f"/portal-funcionario/{FID}/ppp"):
            r = requests.get(API + url, headers=OUTRO)
            assert r.status_code == 404, (url, r.status_code)
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=OUTRO, data={"lat": 1, "lng": 1})
        assert r.status_code == 404
        assert requests.get(f"{API}/portal-funcionario/{FID}/ponto?mes=2026-12").status_code in (401, 403)

    # ---- iter410: ajustes do funcionário removidos (a empresa justifica ou inclui horário)
    def test_08_ajustes_funcionario_removidos(self):
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto/ajustes", headers=STATE["ft"], json={"data": "2026-11-05", "hora": "17:00", "motivo": "TEST_x"})
        assert r.status_code in (404, 405), r.status_code
        assert requests.post(f"{API}/folha/ponto/ajustes/pa_x", headers=OWNER, json={"aprovar": True}).status_code in (404, 405)

    def test_09_empresa_view_and_decide(self):
        r = requests.get(f"{API}/folha/empresas/{EID}/ponto", headers=OWNER, params={"mes": STATE["mes"]})
        assert r.status_code == 200, r.text
        d = r.json()
        f = next(x for x in d["funcionarios"] if x["func_id"] == FID)
        assert f["fora_do_local"] == 1 and f["portal"] is True and "divergencias" in d and "banco_horas" in d
        det = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}", headers=OWNER, params={"mes": STATE["mes"]})
        assert det.status_code == 200 and any(b["tem_selfie"] for b in det.json()["batidas"])
        sf = requests.get(f"{API}/folha/ponto/batidas/{STATE['b1']}/selfie", headers=OWNER)
        assert sf.status_code == 200 and sf.content[:3] == b"\xff\xd8\xff", sf.status_code
        assert requests.get(f"{API}/folha/ponto/batidas/{STATE['b2']}/selfie", headers=OWNER).status_code == 200

    # ---- espelho rules (nov/2026 batidas plantadas)
    def test_10_espelho_rules(self):
        m = {"2026-11-02": ["08:00", "12:00", "13:00", "19:00"], "2026-11-03": ["08:30", "12:00", "13:00", "17:00"],
             "2026-11-04": ["08:05", "12:00", "13:00", "17:00"], "2026-11-05": ["08:00", "12:00", "13:00"], "2026-11-08": ["09:00", "13:00"]}
        docs = [{"batida_id": f"TEST_pb_{d}_{i}", "office_id": OID, "empresa_id": EID, "func_id": FID, "data": d, "hora": h, "em": datetime(2026, 11, 2, tzinfo=timezone.utc),
                 "nsr": 0, "tipo": "x"} for d, hs in m.items() for i, h in enumerate(hs)]
        DB.ponto_batidas.insert_many(docs)
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": "2026-11-09", "hora": None, "motivo": "TEST_atestado"})
        assert r.status_code == 200
        assert requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": "2026-11-05", "hora": "17:00", "motivo": "TEST_incluir saída"}).status_code == 200
        esp = requests.get(f"{API}/portal-funcionario/{FID}/ponto", headers=STATE["ft"], params={"mes": "2026-11"}).json()["espelho"]
        dias = {d["data"]: d for d in esp["dias"]}
        assert dias["2026-11-02"]["extra50"] == 120 and dias["2026-11-03"]["atraso"] == 30 and dias["2026-11-04"]["situacao"] == "ok"
        assert dias["2026-11-05"]["situacao"] == "ok"  # empresa incluiu 17:00
        assert dias["2026-11-08"]["extra100"] == 240 and dias["2026-11-09"]["situacao"] == "abonado"
        assert dias["2026-11-06"]["situacao"] == "falta"  # sem justificativa: falta
        f = esp["folha"]
        assert f["he50"] == 2 and f["he100"] == 4 and f["atrasos_horas"] == 0.5
        assert f["faltas_dias"] == 21 - 4 - 1, f
        STATE["folha_nov"] = f

    def test_11_lancar_na_folha(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/2026-11/lancar", headers=OWNER)
        assert r.status_code == 200 and r.json()["funcionarios"] == 1, r.text
        c = DB.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": "2026-11"})
        lc = c["lancamentos"][FID]
        assert lc["he50"] == 2 and lc["he100"] == 4 and lc["faltas_dias"] == STATE["folha_nov"]["faltas_dias"] and lc["atrasos_horas"] == 0.5
        p = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}/espelho.pdf", headers=OWNER, params={"mes": "2026-11"})
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        DB.folha_competencias.update_one({"_id": c["_id"]}, {"$set": {"status": "fechada"}})
        assert requests.post(f"{API}/folha/empresas/{EID}/ponto/2026-11/lancar", headers=OWNER).status_code == 409
        DB.folha_competencias.update_one({"_id": c["_id"]}, {"$set": {"status": "aberta"}})

    # ---- PPP
    def test_12_ppp(self):
        assert requests.get(f"{API}/portal-funcionario/{FID}/ppp", headers=STATE["ft"]).status_code == 404
        assert requests.get(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/ppp.pdf", headers=OWNER).status_code == 404
        r = requests.put(f"{API}/folha/empresas/{EID}/ppp", headers=OWNER, json={"cnae": "8211-3/00", "resp_nome": "TEST_Eng", "resp_registro": "CREA 1", "resp_nit": "1",
                                                                                "laudo": "LTCAT 2026", "repr_nome": "TEST_Rep", "repr_nit": "2"})
        assert r.status_code == 200 and r.json()["ppp"]["cnae"] == "8211-3/00"
        bad = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/ppp", headers=OWNER,
                           json={"setor": "Prod", "atividades": "Opera prensa", "agentes": [{"tipo": "radiacao", "agente": "X"}]})
        assert bad.status_code == 422
        r = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/ppp", headers=OWNER,
                         json={"setor": "Produção", "atividades": "Opera prensa hidráulica", "agentes": [
                             {"tipo": "fisico", "agente": "Ruído", "intensidade": "92 dB(A)", "tecnica": "NHO-01", "epc_eficaz": False, "epi_eficaz": True, "ca": "12345"}]})
        assert r.status_code == 200
        assert requests.get(f"{API}/portal-funcionario/{FID}/ppp", headers=STATE["ft"]).content[:4] == b"%PDF"
        assert requests.get(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/ppp.pdf", headers=OWNER).content[:4] == b"%PDF"

    # ---- RPA
    def test_13_rpa_calc(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa/calcular", headers=OWNER,
                          json={"nome": "TEST_Auto", "cpf": "111.444.777-35", "servico": "Serviço", "valor": 10000, "data": "2026-12-10", "iss_pct": 5, "iss_retido": True})
        c = r.json()
        assert r.status_code == 200 and c["inss"] == 932.31 and c["iss"] == 500 and c["liquido"] == round(10000 - 932.31 - c["irrf"] - 500, 2) and c["irrf"] > 0
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa/calcular", headers=OWNER,
                          json={"nome": "TEST_Auto", "cpf": "11144477735", "servico": "Serviço", "valor": 1000, "data": "2026-12-10", "iss_pct": 2, "iss_retido": False})
        c = r.json()
        assert c["inss"] == 110 and c["irrf"] == 0 and c["iss"] == 20 and c["liquido"] == 890

    def test_14_rpa_emit_list_pdf_baixa_cancel(self):
        body = {"nome": "TEST_João Autônomo", "cpf": "111.444.777-35", "servico": "Manutenção", "valor": 3000, "data": "2026-12-10", "iss_pct": 2, "iss_retido": True}
        assert requests.post(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, json={**body, "cpf": "123"}).status_code == 422
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, json=body)
        assert r.status_code == 200 and r.json()["calculo"]["inss"] == 330 and r.json()["status"] == "emitido", r.text
        rid = r.json()["rpa_id"]
        r2 = requests.post(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, json={**body, "nome": "TEST_Cancelar"})
        rid2 = r2.json()["rpa_id"]
        assert r2.json()["numero"] == r.json()["numero"] + 1
        lst = requests.get(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, params={"mes": "2026-12"}).json()
        assert {x["rpa_id"] for x in lst["rpas"]} >= {rid, rid2} and lst["totais"]["bruto"] >= 6000
        assert requests.get(f"{API}/folha/empresas/{EID}/rpa/{rid}/pdf", headers=OWNER).content[:4] == b"%PDF"
        # previa: sem Conta Digital aprovada -> 4xx claro (não fazer Pix real)
        pv = requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/previa", headers=OWNER)
        assert 400 <= pv.status_code < 500 and pv.status_code != 422, pv.text
        STATE["previa"] = (pv.status_code, pv.text[:150])
        b = requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/baixa", headers=OWNER)
        assert b.status_code == 200 and b.json()["ok"], b.text
        assert DB.gestao_lanc.count_documents({"office_id": OID, "origem": "rpa", "descricao": {"$regex": "TEST_João"}}) == 1
        assert requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/baixa", headers=OWNER).status_code == 409
        assert requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/cancelar", headers=OWNER).status_code == 409
        assert requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid2}/cancelar", headers=OWNER).status_code == 200
        lst = requests.get(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER).json()
        assert rid2 not in {x["rpa_id"] for x in lst["rpas"]}
        assert next(x for x in lst["rpas"] if x["rpa_id"] == rid)["status"] == "pago"
        STATE["rid"] = rid

    def test_15_pagar_apoio_forbidden(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa/{STATE['rid']}/pagar", headers=APOIO, json={"codigo": "x" * 16})
        assert r.status_code == 403, r.text

    # ---- autorização
    def test_16_apoio_403(self):
        m = "2026-12"
        reqs = [("put", f"/folha/empresas/{EID}/ponto/local", {"raio_m": 200}), ("get", f"/folha/empresas/{EID}/ponto?mes={m}", None),
                ("get", f"/folha/empresas/{EID}/ponto/{FID}?mes={m}", None), ("get", f"/folha/ponto/batidas/{STATE['b1']}/selfie", None),
                ("post", f"/folha/empresas/{EID}/ponto/{m}/lancar", None), ("put", f"/folha/empresas/{EID}/ppp", {}),
                ("get", f"/folha/empresas/{EID}/funcionarios/{FID}/ppp.pdf", None), ("get", f"/folha/empresas/{EID}/rpa", None),
                ("post", f"/folha/empresas/{EID}/rpa/calcular", {"nome": "TEST", "cpf": "11144477735", "servico": "abc", "valor": 10, "data": "2026-12-01"}),
                ("get", f"/folha/empresas/{EID}/ponto/{FID}/espelho.pdf?mes={m}", None), ("post", f"/folha/empresas/{EID}/rpa/{STATE['rid']}/previa", None)]
        bad = []
        for meth, url, body in reqs:
            r = getattr(requests, meth)(API + url, headers=APOIO, **({"json": body} if body is not None else {}))
            if r.status_code != 403:
                bad.append((url, r.status_code))
        assert not bad, bad

    def test_17_other_office_cannot_read(self):
        oo = S["outro"]["office_id"]  # escritório TEST_ do iter336: libera a folha para chegar na checagem de dono da empresa
        DB.subscriptions.update_one({"office_id": oo}, {"$set": {"office_id": oo, "ilimitado": True, "status": "ativa", "folha": True}}, upsert=True)
        for url in (f"/folha/empresas/{EID}/ponto?mes=2026-12", f"/folha/empresas/{EID}/rpa", f"/folha/ponto/batidas/{STATE['b1']}/selfie",
                    f"/folha/empresas/{EID}/funcionarios/{FID}/ppp.pdf", f"/folha/empresas/{EID}/rpa/{STATE['rid']}/pdf"):
            r = requests.get(API + url, headers=OUTRO)
            assert r.status_code in (403, 404), (url, r.status_code)
        r = requests.put(f"{API}/folha/empresas/{EID}/ponto/local", headers=OUTRO, json={"raio_m": 50})
        assert r.status_code in (403, 404)

    def test_18_restore_ui_state(self):  # deixa a selfie opcional para o teste de UI sem câmera
        _envelhecer_batidas()
        print("PREVIA:", STATE.get("previa"))
