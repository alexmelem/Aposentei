"""Simulação: prontidão dos balões previdenciários e regra da média indicada pelo sistema (dados só do caso TESTSIM)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID, CASO = "TESTSIM_prev", "case_TESTSIM_prev"
F = {"chave": f"o:{OID}", "caso_id": CASO}


async def main():
    db = S.db
    await db.casos_periodos.delete_many(F)
    await db.casos_salarios.delete_many(F)
    r = await S._prev_prontidao(OID, "u", CASO, "apos_idade")
    print("vazio", r["pronto"], [f["item"] for f in r["faltas"]])
    assert not r["pronto"] and [f["item"] for f in r["faltas"]] == ["tempo", "media"]
    assert (await S._prev_prontidao(OID, "u", CASO, "mandado_seguranca"))["pronto"]
    await db.casos_periodos.insert_one({**F, "nascimento": "1958-03-10", "sexo": "F", "modo": "periodos",
                                        "periodos": [{"pid": "p1", "empresa": "Loja", "inicio": "1985-01-01", "fim": "2019-10-31"}], "originais": []})
    r = await S._prev_prontidao(OID, "u", CASO, "apos_idade")
    assert [f["item"] for f in r["faltas"]] == ["media"]
    assert (await S._prev_prontidao(OID, "u", CASO, "apos_idade_rural"))["pronto"]
    itens = [{"competencia": f"{m:02d}/{a}", "valor": 3000.0 + (a - 1995) * 10, "empresa": "Loja"} for a in range(1995, 2019) for m in range(1, 13)]
    await db.casos_salarios.insert_one({**F, "itens": itens, "regra": "ec103", "originais": []})
    r = await S._prev_prontidao(OID, "u", CASO, "apos_idade")
    print("completo", r["pronto"])
    assert r["pronto"]
    sd = await S._sal_saida(F)
    print("melhor:", sd["beneficios"]["melhor"], "| indicada:", sd["regra_indicada"], "| aplicada:", sd["regra"], "| auto:", sd["regra_auto"])
    assert sd["regra_auto"] and sd["regra"] == sd["regra_indicada"]
    await db.casos_periodos.delete_many(F)
    await db.casos_salarios.delete_many(F)
    print("OK")

asyncio.run(main())
