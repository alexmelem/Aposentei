# Iter88 helper (in-process): _credits_mark_paid / _render_pdf / startup purge of password_enc
import asyncio, sys, io, json
sys.path.insert(0, "/app/backend")
import server  # noqa


async def main(cmd, arg):
    if cmd == "markpaid":
        await server._credits_mark_paid({"id": arg})
        print(json.dumps({"ok": True}))
    elif cmd == "pdf":
        pdf = server._render_pdf("TEST_Titulo", ["TEST paragrafo um.", "TEST paragrafo dois."])
        from pypdf import PdfReader
        txt = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
        print(json.dumps({"has_footer": "Estimativas matemáticas geradas por software" in txt, "len": len(pdf)}))
    elif cmd == "startup_purge":
        await server._compliance_purge_saved_gov_passwords()
        print(json.dumps({"ok": True}))


asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
