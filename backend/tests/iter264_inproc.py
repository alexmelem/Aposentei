# Iter264 in-process: _ler_doc usa o parser do CNIS (sem IA, sem corte em 60000) e _medias_do_cnis com documento sintético.
# Rodar: cd /app/backend && python tests/iter264_inproc.py  (só imprime contagens)
import asyncio
import sys
import uuid

sys.path.insert(0, "/app/backend")
import server  # noqa: E402

RES = {}


def ok(nome, cond, extra=""):
    RES[nome] = bool(cond)
    print(("PASS " if cond else "FAIL ") + nome, extra)


async def main():
    real = open("/tmp/real/cnis.pdf", "rb").read()  # só em memória, não copia
    chamadas = {"llm": 0, "img": 0}

    async def _no_llm(*a, **k):
        chamadas["llm"] += 1
        raise RuntimeError("IA não deveria ser chamada")

    async def _no_img(*a, **k):
        chamadas["img"] += 1
        raise RuntimeError("IA não deveria ser chamada")
    server._llm_send, server._analyze_image_ai = _no_llm, _no_img
    server._get_object_sync = lambda path: (real, "application/pdf")

    # 1) PROMPT_CNIS (ficha) -> formato do parser com 25 vínculos, sem IA, texto > 60000
    out = await server._ler_doc({"doc_id": "ficha:TEST_x", "storage_path": "x", "content_type": "application/pdf"}, server._ficha.PROMPT_CNIS, "leitura_ficha")
    n = len(out.get("vinculos") or [])
    comps = sum(len(v["remuneracoes"]) for v in out["vinculos"])
    ok("ler_doc_ficha_parser", out.get("fonte") == "texto_do_extrato" and n == 25, f"vinculos={n} comps={comps}")
    ok("ler_doc_ficha_sem_ia", chamadas["llm"] == 0 and chamadas["img"] == 0)
    # competências de páginas finais (texto passa de 60000): última competência mais recente que 2020
    ult = max((x["competencia"][3:], x["competencia"][:2]) for v in out["vinculos"] for x in v["remuneracoes"])
    ok("ler_doc_nao_corta_60000", int(ult[0]) >= 2020, f"ultima_comp_ano={ult[0]}")

    # 2) SIM_CNIS_PROMPT -> para_simulacao (remuneracoes somadas), doc em documents (grava cache -> usar doc sintético TEST_)
    did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
    uid = f"TEST_user_{uuid.uuid4().hex[:8]}"
    await server.db.documents.insert_one({"doc_id": did, "user_id": uid, "kind": "cnis", "storage_path": "x", "content_type": "application/pdf",
                                          "created_at": server.now_utc(), "deleted_at": None})
    try:
        d = await server.db.documents.find_one({"doc_id": did}, {"_id": 0})
        sim = await server._ler_doc(d, server.SIM_CNIS_PROMPT, "leitura_sim")
        ok("ler_doc_sim_formato", sim.get("fonte") == "texto_do_extrato" and len(sim.get("remuneracoes") or []) > 400 and all("ultima" in v for v in sim["vinculos"]),
           f"rems={len(sim.get('remuneracoes') or [])}")
        cache = (await server.db.documents.find_one({"doc_id": did}, {"_id": 0, "leitura_sim": 1})).get("leitura_sim")
        ok("ler_doc_sim_cache_gravado", bool(cache and cache.get("remuneracoes")))
        ok("ler_doc_sem_ia_2", chamadas["llm"] == 0)
        # 3) _medias_do_cnis com o doc sintético (cache) -> media_80_centavos
        mc = await server._medias_do_cnis(uid)
        ok("medias_do_cnis_real", (mc.get("media_80_centavos") or 0) > 0 and (mc.get("media_centavos") or 0) > 0 and mc["media_80_centavos"] >= mc["media_centavos"],
           f"keys={sorted(mc)[:8]}")
        # 4) _medias_do_cnis com leitura sintética pequena
        await server.db.documents.update_one({"doc_id": did}, {"$set": {"leitura_sim": {"remuneracoes": [{"competencia": f"{m:02d}/2021", "valor": 2000.0 + m * 100} for m in range(1, 13)] + [{"competencia": "1/2022", "valor": 3000}]}}})
        mc2 = await server._medias_do_cnis(uid)
        ok("medias_do_cnis_sintetico", (mc2.get("media_80_centavos") or 0) > 0, f"m80={mc2.get('media_80_centavos')} m100={mc2.get('media_centavos')}")
        # 5) sem CNIS -> {}
        ok("medias_do_cnis_sem_doc", await server._medias_do_cnis(f"TEST_none_{uuid.uuid4().hex[:6]}") == {})
    finally:
        await server.db.documents.delete_one({"doc_id": did})

    # 6) texto que não é CNIS -> vai para a IA (mock chamado)
    import io
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    cv = canvas.Canvas(b)
    for k in range(12):
        cv.drawString(40, 800 - k * 20, f"Documento qualquer sem formato de extrato linha {k} com bastante texto para passar de duzentos caracteres.")
    cv.save()
    server._get_object_sync = lambda path: (b.getvalue(), "application/pdf")
    try:
        await server._ler_doc({"doc_id": "ficha:TEST_y", "storage_path": "x", "content_type": "application/pdf"}, server._ficha.PROMPT_CNIS, "leitura_ficha")
    except Exception as e:
        print("  nao-cnis ->", type(e).__name__, getattr(e, "detail", ""))
    ok("ler_doc_nao_cnis_usa_ia", chamadas["llm"] == 1)
    print("RESULT", sum(RES.values()), "/", len(RES))


asyncio.run(main())
