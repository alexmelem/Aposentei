"""Conferência automática da NF do repasse (valor + CNPJ do app + CPF/CNPJ do indicador), aprovar/recusar e ranking."""
import os, asyncio, uuid, datetime, requests
from motor.motor_asyncio import AsyncIOMotorClient

B = "http://localhost:8001/api"
db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
run = lambda c: asyncio.get_event_loop().run_until_complete(c)
DOC_IND = "52998224725"  # CPF válido do indicador de teste
TOMADOR = "29242165000151"


def tok(e, p):
    return requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()["session_token"]


def xml(valor, prest, toma):
    return (f"<CompNfse><Nfse><InfNfse><ValoresNfse><ValorLiquidoNfse>{valor}</ValorLiquidoNfse></ValoresNfse><Servico><Valores><ValorServicos>{valor}</ValorServicos></Valores></Servico>"
            f"<PrestadorServico><IdentificacaoPrestador><CpfCnpj><Cpf>{prest}</Cpf></CpfCnpj></IdentificacaoPrestador></PrestadorServico>"
            f"<TomadorServico><IdentificacaoTomador><CpfCnpj><Cnpj>{toma}</Cnpj></CpfCnpj></IdentificacaoTomador></TomadorServico></InfNfse></Nfse></CompNfse>").encode()


def test_conferencia_ranking():
    adm = {"Authorization": f"Bearer {tok('equipe@inssfacil.com', 'EquipeINSS2026')}"}
    cli = {"Authorization": f"Bearer {tok('teste@inssfacil.com', 'teste123')}"}
    code = "TSTNF" + uuid.uuid4().hex[:4].upper()
    assert requests.post(f"{B}/admin/promo-codes", headers=adm, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "TEST Ind"}).status_code == 200
    try:
        assert requests.put(f"{B}/parceiro/codigos/{code}/doc", headers=cli, json={"doc": "111.111.111-11"}).status_code == 400
        r = requests.put(f"{B}/parceiro/codigos/{code}/doc", headers=cli, json={"doc": "529.982.247-25"})
        assert r.status_code == 200 and r.json()["doc"] == "529.982.247-25"
        assert requests.get(f"{B}/parceiro/resumo", headers=cli).json()["tomador_cnpj"] == "29.242.165/0001-51"
        agora = datetime.datetime.now(datetime.timezone.utc)
        rids = []
        for _ in range(2):
            rid = "rp_" + uuid.uuid4().hex[:12]
            rids.append(rid)
            run(db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": agora.strftime("%Y-%m"), "valor": 12.5, "status": "aguardando_nf", "criado_em": agora}))
        # nota com valor errado -> em conferência pela equipe (PIX parado)
        r = requests.post(f"{B}/parceiro/repasses/{rids[0]}/nf", headers=cli, files={"file": ("nf.xml", xml("99.00", DOC_IND, TOMADOR), "text/xml")})
        assert r.status_code == 200 and r.json()["status"] == "nf_em_analise", r.text
        lst = requests.get(f"{B}/admin/parceiros/repasses", headers=adm).json()
        it = next(x for x in lst["repasses"] if x["repasse_id"] == rids[0])
        assert not it["conferencia"]["ok"] and any("valor" in p for p in it["conferencia"]["problemas"])
        # equipe pede outra nota: volta a aguardar, com motivo para o indicador
        r = requests.post(f"{B}/admin/parceiros/repasses/{rids[0]}/recusar", headers=adm, json={"motivo": "Valor diferente do repasse"})
        assert r.status_code == 200 and r.json()["status"] == "aguardando_nf"
        res = requests.get(f"{B}/parceiro/resumo", headers=cli).json()
        rr = next(x for c in res["codigos"] if c["code"] == code for x in c["repasses"] if x["repasse_id"] == rids[0])
        assert rr["recusa"] == "Valor diferente do repasse"
        # nota certa -> conferência ok, PIX tentado (sem saldo/sem chave na prévia)
        r = requests.post(f"{B}/parceiro/repasses/{rids[0]}/nf", headers=cli, files={"file": ("nf.xml", xml("12.50", DOC_IND, TOMADOR), "text/xml")})
        assert r.status_code == 200 and r.json()["status"] in ("pago", "sem_pix", "erro_pix"), r.text
        # tomador errado -> em conferência; equipe aprova -> sai da conferência
        r = requests.post(f"{B}/parceiro/repasses/{rids[1]}/nf", headers=cli, files={"file": ("nf.xml", xml("12.50", DOC_IND, "11222333000181"), "text/xml")})
        assert r.json()["status"] == "nf_em_analise"
        # papéis trocados (app como prestador, indicador como tomador) não passam
        rid3 = "rp_" + uuid.uuid4().hex[:12]
        run(db.parceiro_repasses.insert_one({"repasse_id": rid3, "code": code, "mes": agora.strftime("%Y-%m"), "valor": 12.5, "status": "aguardando_nf", "criado_em": agora}))
        trocado = xml("12.50", DOC_IND, TOMADOR).replace(b"<Cpf>" + DOC_IND.encode() + b"</Cpf>", b"<Cnpj>" + TOMADOR.encode() + b"</Cnpj>", 1)
        trocado = trocado.replace(b"<IdentificacaoTomador><CpfCnpj><Cnpj>" + TOMADOR.encode(), b"<IdentificacaoTomador><CpfCnpj><Cpf>" + DOC_IND.encode(), 1).replace(DOC_IND.encode() + b"</Cnpj>", DOC_IND.encode() + b"</Cpf>")
        r = requests.post(f"{B}/parceiro/repasses/{rid3}/nf", headers=cli, files={"file": ("nf.xml", trocado, "text/xml")})
        assert r.json()["status"] == "nf_em_analise", r.text
        r = requests.post(f"{B}/admin/parceiros/repasses/{rids[1]}/aprovar", headers=adm)
        assert r.status_code == 200 and r.json()["status"] in ("pago", "sem_pix", "erro_pix")
        assert requests.post(f"{B}/admin/parceiros/repasses/{rids[1]}/aprovar", headers=adm).status_code == 409
        # CNPJ do app editável e validado
        assert requests.put(f"{B}/admin/parceiros/config", headers=adm, json={"tomador_cnpj": "123"}).status_code == 400
        assert requests.put(f"{B}/admin/parceiros/config", headers=adm, json={"tomador_cnpj": "29.242.165/0001-51"}).status_code == 200
        # ranking do mês
        run(db.rateios.insert_one({"payment_id": "pay_" + uuid.uuid4().hex[:8], "code": code, "valor": 10.0, "bruto": 100.0, "em": agora, "status": "aguardando_nf", "repasse_id": None}))
        rk = requests.get(f"{B}/admin/parceiros/ranking", headers=adm).json()
        ln = next(x for x in rk["ranking"] if x["code"] == code)
        assert ln["gerado"] == 100.0 and ln["parte"] == 10.0 and ln["pagamentos"] == 1
        assert requests.get(f"{B}/admin/parceiros/ranking", headers=cli).status_code in (401, 403)
    finally:
        run(db.rateios.delete_many({"code": code}))
        run(db.parceiro_repasses.delete_many({"code": code}))
        run(db.promo_codes.delete_one({"code": code}))
