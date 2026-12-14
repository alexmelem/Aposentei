# Iter274 ad-hoc: descobre a exceção escondida pelo suppress() em tempo_quadro (cenário "Sem Professor" some com Especial 15)
import asyncio, json, sys, traceback
sys.path.insert(0, "/app/backend")
import server as S  # noqa: E402

d = json.load(open("/tmp/ui274.json"))


async def main():
    uid = d["uid"]
    q = await S._tempo_do_usuario(uid)
    sim = await S.db.simulacoes.find_one({"user_id": uid}, {"_id": 0, "entrada": 1})
    e = sim["entrada"]
    vs = await S._vinculos_do_usuario(uid)
    tps = await S._tipos_do_usuario(uid, vs, e.get("categoria") or "geral")
    arg = {"sexo": e.get("sexo") or "", "nascimento": e.get("nascimento"), "categoria": "geral"}
    print("tps", tps)
    print(S._resumo_cenario("Com", e, q))
    for t in [t for t in dict.fromkeys(v["tipo"] for v in tps.values()) if t != "comum"]:
        alt = {k: ({**v, "tipo": "comum"} if v["tipo"] == t else v) for k, v in tps.items()}
        try:
            qa = S._tt.montar(vs, tipos=alt, **arg)
            print(t, "principal", qa["categoria_principal"], "bonus", qa["bonus_conversao_meses"])
            print(S._resumo_cenario(f"Sem {t}", e, qa))
        except Exception:
            traceback.print_exc()

asyncio.run(main())
