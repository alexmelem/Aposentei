# Iteration 97: fallback - invalid own Gemini key stored encrypted -> Claude answers and last_error is filled; record removed at the end
import asyncio
import io
import os
import sys

sys.path.insert(0, "/app/backend")
os.chdir("/app/backend")
import server  # noqa: E402


def _png():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (700, 300), "white")
    ImageDraw.Draw(img).text((30, 30), "CARTEIRA DE TRABALHO - TEST JOAO - ADMISSAO 01/02/1990", fill="black")
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


async def main():
    db = server.db
    existing = await db.app_settings.find_one({"key": "gemini_own"})
    if existing:
        print("ABORT: a gemini_own record already exists; not touching it")
        return
    nonce = os.urandom(12)
    ct = server._AESGCM(server._PROT_KEY).encrypt(nonce, b"AIzaSyINVALID_TEST_KEY_000000000000000", b"gemini_own")
    await db.app_settings.insert_one({"key": "gemini_own", "nonce": nonce, "ct": ct, "hint": "...TEST", "saved_by": "TEST_iter97"})
    try:
        print("own key decrypted:", (await server._gemini_own_key() or "")[:12])
        out = await server._llm_send("Responda em uma frase curta.", "Diga 'oi' em português.")
        print("_llm_send OK:", out[:120])
        g = await db.app_settings.find_one({"key": "gemini_own"}, {"_id": 0, "last_error": 1, "last_error_at": 1, "warned_at": 1})
        print("after llm_send last_error:", (g.get("last_error") or "")[:120], "| warned_at set:", bool(g.get("warned_at")))
        await db.app_settings.update_one({"key": "gemini_own"}, {"$set": {"last_error": None}})
        txt = await server._analyze_image_ai(_png(), "image/png", "Que documento é este? Responda em uma linha.")
        print("_analyze_image_ai OK:", txt[:160])
        g = await db.app_settings.find_one({"key": "gemini_own"}, {"_id": 0, "last_error": 1})
        print("after vision last_error:", (g.get("last_error") or "")[:120])
        # PDF path through Claude (pypdfium2)
        from PIL import Image
        pb = io.BytesIO()
        Image.open(io.BytesIO(_png())).convert("RGB").save(pb, "PDF")
        txt = await server._analyze_image_ai(pb.getvalue(), "application/pdf", "Que documento é este? Responda em uma linha.")
        print("_analyze_image_ai PDF OK:", txt[:160])
    finally:
        r = await db.app_settings.delete_one({"key": "gemini_own", "saved_by": "TEST_iter97"})
        print("cleanup gemini_own deleted:", r.deleted_count)
        r = await db.support_messages.delete_many({"message_id": {"$in": sys.argv[1:]}})
        print("cleanup support msgs:", r.deleted_count)


asyncio.run(main())
