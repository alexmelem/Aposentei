# Chamada real SÓ LEITURA à eMensageria (lista de certificados) para ver como o bloqueio do Cloudflare chega ao app
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
import httpx
import emensageria as em


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    base, extra = em.destino()
    print("via_relay:", base != em.BASE)
    try:
        em.tenant()
        print("tenant configurado: sim")
    except em.ErroEm as e:
        print("tenant:", e.dados)
        return
    try:
        r = await em.chamar(db, "GET", em.esocial("certificados/"))
        print("OK tipo:", type(r).__name__)
    except em.ErroEm as e:
        print("ErroEm status:", e.status, "| msgs:", em.mensagens(e.dados, e.status)[0][:300])
    # Cru, sem token, para ver o formato do bloqueio
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(em.BASE + em.esocial("certificados/"), headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        t = r.text or ""
        print("raw status", r.status_code, "server", r.headers.get("server"), "cf-ray" in r.headers, "has 'challenge':", "challenge" in t[:3000].lower(), "| title:", t[t.find("<title>"):t.find("</title>")][:120])

asyncio.run(main())
