# Limpa pastas de teste criadas no Drive do app pelo teste de petição (iteração 82). Uso: python drive_cleanup_it82.py [prefixo_nome]
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa

PREFIX = sys.argv[1] if len(sys.argv) > 1 else "TEST82 Cliente"


async def main():
    mode, root = await server._drive_mode()
    if mode == "service_account":
        svc = server._sa_drive_service(server._sa_info())
    else:
        svc = server._drive_service((await server._google_settings())["refresh_token"])
    q = f"name contains '{PREFIX}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    for f in svc.files().list(q=q, fields="files(id,name)").execute().get("files", []):
        if f["name"].startswith(PREFIX) or PREFIX in f["name"]:
            svc.files().update(fileId=f["id"], body={"trashed": True}).execute()
            print("trashed", f["name"], f["id"])

asyncio.new_event_loop().run_until_complete(main())
