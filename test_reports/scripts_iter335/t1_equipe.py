# Iter335: Equipe tab (office-team) em todos os tipos; barra centralizada 1920; voltar do /escritorio -> home; erros de console
import json, re
BASE = "https://inss-facil-1--5mquyybl.preview.emergentagent.com"
D = json.load(open("/tmp/ui_iter327.json"))
errs = []


async def login(page, tok):
    await page.goto(BASE + "/", wait_until="domcontentloaded")
    await page.evaluate("t => { localStorage.clear(); localStorage.setItem('inss_facil_token', JSON.stringify(t)); }", tok)


async def run(page):
    page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:200]))
    for vw in (390, 1920):
        await page.set_viewport_size({"width": vw, "height": 844 if vw == 390 else 1080})
        for k in ("esc", "cont", "emp", "apoio"):
            n0 = len(errs)
            await login(page, D[k]["token"])
            await page.goto(BASE + "/escritorio", wait_until="domcontentloaded")
            try:
                await page.wait_for_selector('[data-testid="office-tab-Equipe"]', timeout=20000)
                await page.click('[data-testid="office-tab-Equipe"]', force=True)
                await page.wait_for_timeout(1200)
                team = page.locator('[data-testid="office-team"]')
                vis = await team.count() and await team.first.is_visible()
                txt = (await team.first.inner_text())[:160].replace("\n", " | ") if vis else ""
                inv = await page.locator('[data-testid="office-invite-email"]').count()
                sel = await page.locator('[data-testid="office-tab-Equipe"]').get_attribute("aria-selected")
                print(f"[{vw}][{k}] Equipe team_visible={bool(vis)} invite_field={inv} aria-selected={sel} :: {txt}")
                if vw == 1920 and k == "esc":
                    geo = await page.evaluate("""() => { const b = document.querySelector('[data-testid="barra-inferior"]'); const items = [...b.querySelectorAll('[role="tab"]')].map(e => e.getBoundingClientRect());
                      return {barW: Math.round(b.getBoundingClientRect().width), first: Math.round(items[0].left), last: Math.round(items[items.length-1].right), n: items.length}; }""")
                    print(f"  bar geometry 1920: {geo}  leftGap={geo['first']} rightGap={geo['barW']-geo['last']}")
                    await page.screenshot(path="/tmp/i335_equipe_1920.jpg", quality=40, full_page=False)
                if vw == 390 and k == "esc":
                    await page.screenshot(path="/tmp/i335_equipe_390.jpg", quality=40, full_page=False)
                if k == "apoio" and vw == 390:
                    await page.click('[data-testid="office-tab-Clientes"]', force=True)
                    await page.wait_for_timeout(2500)
                    body = await page.inner_text("body")
                    print("  apoio Clientes: erro_carregar=", "Não foi possível carregar os clientes" in body)
                # voltar
                if k == "esc":
                    await page.click('[data-testid="header-back"]', force=True)
                    await page.wait_for_timeout(2500)
                    print(f"  back -> {page.url.replace(BASE, '')}")
            except Exception as e:
                print(f"[{vw}][{k}] EXC {str(e)[:150]}")
            new = [x for x in errs[n0:] if not re.search(r"Download the React DevTools|aria-hidden|pointerEvents|shadow|useNativeDriver", x)]
            print(f"  console errors: {new[:4]}")

