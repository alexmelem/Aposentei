"""Simulação: ponto (batida, comprovante, ajuste, espelho, lançar na folha), PPP e RPA. Dados só TESTSIM_pt."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402
import ponto as P  # noqa: E402
from datetime import date

OID, EID, FID = "TESTSIM_pt", "TESTSIM_pt_emp", "TESTSIM_pt_f1"
COLS = ("ponto_banco", "ponto_dias", "folha_empresas", "folha_funcionarios", "ponto_batidas", "ponto_ajustes", "folha_competencias", "rpas", "gestao_lanc", "folha_eventos")


async def main():
    db = S.db
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    # cálculo puro do espelho
    j = {"entrada": "08:00", "saida": "17:00", "intervalo": 60, "dias": [0, 1, 2, 3, 4]}
    m = {"2026-11-02": ["08:00", "12:00", "13:00", "19:00"],   # seg: 2h extra
         "2026-11-03": ["08:30", "12:00", "13:00", "17:00"],   # ter: 30 min atraso
         "2026-11-04": ["08:05", "12:00", "13:00", "17:00"],   # qua: 5 min (tolerância)
         "2026-11-05": ["08:00", "12:00", "13:00"],            # qui: batida faltando
         "2026-11-08": ["09:00", "13:00"]}                     # dom: 4h a 100%
    e = P.espelho("2026-11", j, m, {"2026-11-09"}, set(), "2026-01-01", "", date(2026, 12, 1))
    f = e["folha"]
    uteis = sum(1 for d in range(1, 31) if date(2026, 11, d).weekday() < 5)
    assert f["he50"] == 2 and f["he100"] == 4 and f["atrasos_horas"] == 0.5, f
    assert f["faltas_dias"] == uteis - 4 - 1, (f, uteis)  # 4 dias úteis com batida (1 incompleto), 1 abonado
    assert e["totais"]["incompletos"] == 1 and e["totais"]["divergencias"] == 4 + f["faltas_dias"], e["totais"]  # extra, atraso, faltando, domingo + faltas
    e2 = P.espelho("2026-11", j, m, {"2026-11-09"}, set(), "2026-01-01", "", date(2026, 12, 1), tolerancia=30, decisoes={"2026-11-02": "justificado"})
    assert e2["folha"]["he50"] == 0 and e2["folha"]["he100"] == 4 and e2["folha"]["atrasos_horas"] == 0, e2["folha"]  # tolerância 30 cobre o atraso de 30
    assert P.espelho("2026-11", j, {"2026-11-02": ["08:00", "12:00", "12:30", "17:30"]}, set(), set(), "2026-11-02", "2026-11-02", date(2026, 12, 1))["dias"][1]["situacao"].endswith("almoço curto")
    fer = P.feriados_ano(2026, False, [{"data": "25/01", "nome": "Aniversário de SP"}, {"data": "2027-07-09", "nome": "Só 2027"}])
    assert fer["2026-04-03"] == "Sexta-feira Santa" and fer["2026-01-25"] == "Aniversário de SP" and "2027-07-09" not in fer and "2026-02-17" not in fer
    ef = P.espelho("2026-11", j, {"2026-11-20": ["08:00", "12:00"]}, set(), set(), "2026-01-01", "", date(2026, 12, 1), feriados=P.feriados_ano(2026))
    d20, d02 = ef["dias"][19], ef["dias"][1]
    assert d20["situacao"].startswith("feriado trabalhado") and d20["extra100"] == 240 and d02["situacao"].startswith("feriado: Finados") and d02["previsto"] == 0, (d20, d02)
    assert ef["totais"]["feriados"] == 3  # 02, 15, 20/11
    jn = {"tipo": "ciclo", "entrada": "19:00", "saida": "07:00", "intervalo": 60, "trabalha": 1, "folga": 1, "inicio": "2026-11-01"}
    en = P.espelho("2026-11", jn, {"2026-11-01": ["19:00", "23:00"], "2026-11-02": ["00:00", "07:05"], "2026-11-03": ["19:00", "23:00"], "2026-11-04": ["00:00", "09:00"]}, set(), set(), "2026-01-01", "", date(2026, 12, 1))
    assert en["dias"][0]["situacao"] == "ok" and en["dias"][1]["situacao"] == "folga" and en["dias"][2]["extra50"] == 120 and en["dias"][4]["situacao"] == "falta", en["dias"][:5]
    ja = {"tipo": "alternado", "dias": [0, 1, 2, 3, 4], "inicio": "2026-11-02", "entrada": "06:00", "saida": "14:00", "intervalo": 60,
          "turnos": [{"entrada": "06:00", "saida": "14:00", "intervalo": 60}, {"entrada": "14:00", "saida": "22:00", "intervalo": 60}]}
    assert P.turno_do_dia(ja, date(2026, 11, 10))["entrada"] == "14:00" and P.turno_do_dia(ja, date(2026, 11, 17))["entrada"] == "06:00" and P.turno_do_dia(ja, date(2026, 11, 8)) is None
    print("escalas ok")
    assert [P.tipo_batida(i) for i in range(4)] == ["entrada", "saída para almoço", "volta do almoço", "saída"]
    print("espelho ok")
    r = P.rpa(10000, 5, True)
    assert r["inss"] == round(8475.55 * .11, 2) and r["iss"] == 500 and r["liquido"] == round(10000 - r["inss"] - r["irrf"] - 500, 2), r
    assert P.rpa(1000)["irrf"] == 0 and P.rpa(1000)["inss"] == 110
    print("rpa calc ok")
    # rotas
    await db.folha_empresas.insert_one({"office_id": OID, "empresa_id": EID, "razao": "Empresa Teste Ponto", "cnpj": "00.000.000/0001-00", "ponto": {"lat": -23.55, "lng": -46.63, "raio_m": 200}})
    await db.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "nome": "Ana Ponto", "cpf": "52998224725", "admissao": "2026-01-01", "salario": 2200, "ativo": True, "portal_user_id": "TESTSIM_u"})
    user = {"user_id": "TESTSIM_u", "cpf": "52998224725", "name": "Ana Ponto"}
    N = []
    async def notify(u, t, x, *a, **k): N.append(t)
    async def donos(oid): return ["dono"]
    S._notify, S._baas_donos = notify, donos
    class Foto:
        content_type = "image/jpeg"
        async def read(self): return b"\xff\xd8fakejpeg"
    S._put_object_sync = lambda *a, **k: {"ok": True}
    for args in ((None, None, None, Foto()), (-23.55, -46.63, 10, None)):
        try:
            await S.ponto_bater(FID, *args, user)
            raise SystemExit("bateu sem local ou sem selfie")
        except S.HTTPException as x:
            assert x.status_code == 422
    b = await S.ponto_bater(FID, -23.55, -46.63, 10, Foto(), user)
    assert b["nsr"] >= 1 and not b["fora_do_local"] and b["tipo"] == "entrada", b
    try:
        await S.ponto_bater(FID, -23.0, -46.0, 10, Foto(), user)
        raise SystemExit("deveria bloquear 1 min")
    except S.HTTPException as x:
        assert x.status_code == 429
    await db.ponto_batidas.update_many({"office_id": OID}, {"$set": {"em": S.now_utc() - S.timedelta(minutes=5)}})
    await db.folha_funcionarios.update_one({"office_id": OID, "func_id": FID}, {"$set": {"ponto_ult": S.now_utc() - S.timedelta(minutes=5)}})
    b2 = await S.ponto_bater(FID, -23.0, -46.0, 10, Foto(), user)
    assert b2["fora_do_local"] and b2["tipo"] == "saída para almoço" and "Ponto batido fora do local" in N
    cp = await S.ponto_comprovante(FID, b["batida_id"], user)
    assert cp.body[:4] == b"%PDF"
    try:
        await S.ponto_comprovante(FID, b["batida_id"], {"user_id": "outro", "cpf": "11144477735"})
        raise SystemExit("outro viu comprovante")
    except S.HTTPException as x:
        assert x.status_code == 404
    hoje = S.datetime.now(S.TZ).date()
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "dono", "office": {"office_id": OID, "kind": "contabil", "name": "T"}, "isento": True, "areas": None}
    ont = (hoje - S.timedelta(days=1)).isoformat()
    await S.ponto_abonar(EID, FID, S.PontoAjusteIn(data=ont, hora="08:00", motivo="Incluído pela empresa"), ctx)
    try:
        await S.ponto_dia_decidir(EID, FID, ont, S.PontoDiaIn(decisao="justificar"), ctx)
        raise SystemExit("justificou sem motivo")
    except S.HTTPException as x:
        assert x.status_code == 422
    await S.ponto_dia_decidir(EID, FID, ont, S.PontoDiaIn(decisao="justificar", motivo="Consulta médica"), ctx)
    mes = hoje.strftime("%Y-%m")
    meu = await S.ponto_meu(FID, mes, user)
    assert len(meu["batidas"]) == 2 and meu["proxima"] in ("volta do almoço", "entrada")
    d_ont = next(x for x in meu["espelho"]["dias"] if x["data"] == ont)
    assert d_ont["decisao"] == "justificado" and d_ont["motivo"] == "Consulta médica", d_ont
    try:
        await S.ponto_abonar(EID, FID, S.PontoAjusteIn(data="2020-01-01", motivo="antigo"), ctx)
        raise SystemExit("abonou 2020")
    except S.HTTPException as x:
        assert x.status_code == 422
    emp = await S.ponto_empresa(EID, mes, ctx)
    assert emp["funcionarios"][0]["fora_do_local"] == 1 and "divergencias" in emp
    r = await S.ponto_lancar_folha(EID, mes, ctx)
    assert r["funcionarios"] == 1
    c = await db.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": mes})
    assert "faltas_dias" in c["lancamentos"][FID], c["lancamentos"]
    assert (await S.ponto_espelho_pdf(EID, FID, mes, ctx)).body[:4] == b"%PDF"
    assert (await S.ponto_relatorio_pdf(EID, mes, ctx)).body[:4] == b"%PDF"
    # banco de horas: extras/negativas vão para o saldo; acerto paga na folha
    await S.ponto_local(EID, S.PontoLocalIn(lat=-23.55, lng=-46.63, raio_m=200, tolerancia_min=10, banco_horas=True), ctx)
    await db.ponto_batidas.insert_many([{"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": f"pb_TS{i}", "data": f"{mes}-01", "hora": h, "em": S.now_utc(), "nsr": 900 + i}
                                        for i, h in enumerate(["07:00", "12:00", "13:00", "19:00"])])  # 10h num dia (se o dia 1 for útil: 2h extra)
    await S.ponto_lancar_folha(EID, mes, ctx)
    c = await db.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": mes})
    assert c["lancamentos"][FID]["he50"] == 0 and c["lancamentos"][FID]["atrasos_horas"] == 0, c["lancamentos"]
    bk = await S._pt_banco(OID, FID)
    assert bk["movimentos"] and bk["saldo_min"] == bk["credito_min"] - bk["debito_min"]
    if bk["saldo_min"]:
        r = await S.ponto_banco_acertar(EID, FID, S.PontoBancoAcertoIn(comp=mes), ctx)
        assert r["ok"] and (await S._pt_banco(OID, FID))["saldo_min"] == 0
    meu2 = await S.ponto_meu(FID, mes, user)
    assert meu2["banco"] is not None
    print("banco ok")
    fs = await S.ponto_feriados(EID, 2026, ctx)
    assert any(x["nome"] == "Natal" for x in fs["feriados"])
    await S.ponto_local(EID, S.PontoLocalIn(lat=-23.55, lng=-46.63, tolerancia_min=10, feriados_locais=[S.FeriadoLocalIn(data="25/01", nome="Aniversário da cidade")]), ctx)
    fs = await S.ponto_feriados(EID, 2026, ctx)
    assert next(x for x in fs["feriados"] if x["data"] == "2026-01-25")["local"] is True
    for ruim in ({"tipo": "ciclo", "entrada": "07:00", "saida": "19:00", "intervalo": 60, "dias": []},
                 {"tipo": "alternado", "entrada": "06:00", "saida": "14:00", "inicio": "2026-11-02", "dias": [0], "turnos": [{"entrada": "06:00", "saida": "14:00"}]}):
        try:
            await S.ponto_jornada(EID, FID, S.JornadaIn(**ruim), ctx)
            raise SystemExit("aceitou escala inválida")
        except S.HTTPException as x:
            assert x.status_code == 422
    r = await S.ponto_jornada(EID, FID, S.JornadaIn(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-11-01", dias=[]), ctx)
    assert r["minutos_dia"] == 660 and "12x36" in r["descricao"], r
    # lembrete de ponto esquecido: entrada 00:00 sem batida hoje (dia de semana qualquer)
    await db.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"jornada": {"entrada": "00:00", "saida": "23:59", "intervalo": 0, "dias": [0, 1, 2, 3, 4, 5, 6]}}})
    await db.ponto_batidas.update_many({"func_id": FID, "data": S.datetime.now(S.TZ).date().isoformat()}, {"$set": {"anulada": True}})
    await db.cobranca_avisos.delete_many({"key": {"$regex": f"^ponto:{FID}:"}})
    N.clear()
    if S.datetime.now(S.TZ).date().isoformat() not in S._pt_feriados(await db.folha_empresas.find_one({"empresa_id": EID}), hoje.year):
        await S._ponto_lembretes(); await S._ponto_lembretes()
        assert N.count("Você esqueceu de bater o ponto?") == 1, N
    await db.cobranca_avisos.delete_many({"key": {"$regex": f"^ponto:{FID}:"}})
    print("feriados e lembretes ok")
    print("ponto rotas ok")
    try:
        await S.ppp_pdf_meu(FID, user)
        raise SystemExit("ppp vazio")
    except S.HTTPException as x:
        assert x.status_code == 404
    await S.ppp_empresa(EID, S.PppEmpresaIn(cnae="8211-3/00", resp_nome="Eng. Teste", resp_registro="CREA 123"), ctx)
    await S.ppp_func(EID, FID, S.PppFuncIn(setor="Produção", atividades="Opera prensa hidráulica", agentes=[S.PppAgenteIn(tipo="fisico", agente="Ruído", intensidade="92 dB(A)", epi_eficaz=True, ca="12345")]), ctx)
    assert (await S.ppp_pdf_meu(FID, user)).body[:4] == b"%PDF"
    print("ppp ok")
    rp = await S.rpa_novo(EID, S.RpaIn(nome="João Autônomo", cpf="111.444.777-35", servico="Manutenção elétrica", valor=3000, data=hoje.isoformat(), iss_pct=2, iss_retido=True), ctx)
    assert rp["numero"] >= 1 and rp["calculo"]["inss"] == 330
    assert (await S.rpa_pdf(EID, rp["rpa_id"], ctx)).body[:4] == b"%PDF"
    try:
        await S.rpa_previa(EID, rp["rpa_id"], ctx)
    except S.HTTPException as x:
        assert x.status_code in (404, 409, 422, 403), x.detail
    pg = await S.rpa_baixa(EID, rp["rpa_id"], ctx)
    assert pg["ok"]
    assert await db.gestao_lanc.count_documents({"office_id": OID, "origem": "rpa"}) == 1
    try:
        await S.rpa_baixa(EID, rp["rpa_id"], ctx)
        raise SystemExit("baixa dupla")
    except S.HTTPException as x:
        assert x.status_code == 409
    lst = await S.rpa_lista(EID, None, ctx)
    assert lst["totais"]["bruto"] == 3000
    print("rpa ok")
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
