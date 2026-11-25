import asyncio, os
from playwright.async_api import async_playwright

BASE = os.environ["BASE"]
OUT = "/tmp/vid"
os.makedirs(OUT, exist_ok=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=None)
        pg = await b.new_page(viewport={"width": 390, "height": 760}, device_scale_factor=2)
        await pg.goto(f"{BASE}/api/web/login", wait_until="domcontentloaded")
        await pg.wait_for_timeout(6000)
        await pg.get_by_test_id("login-email").fill("teste@inssfacil.com")
        await pg.get_by_test_id("login-password").fill("teste123")
        await pg.get_by_test_id("login-submit").click()
        await pg.wait_for_timeout(6000)
        await pg.screenshot(path=f"{OUT}/s1_home.png")
        for i, path in enumerate(["/api/web/plans", "/api/web/adhesion", "/api/web/laudo", "/api/web/documents"]):
            await pg.goto(f"{BASE}{path}", wait_until="domcontentloaded")
            await pg.wait_for_timeout(6000)
            await pg.screenshot(path=f"{OUT}/s{i + 2}.png")
        await b.close()

asyncio.run(main())
