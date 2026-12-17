# Iter335: Serviços > Cadastrar novo cliente abre form na aba Clientes; salvar volta a Serviços; Cancelar fica; criação de caso envia X-Office-Id
import json, re, time
BASE = "https://inss-facil-1--5mquyybl.preview.emergentagent.com"
D = json.load(open("/tmp/ui_iter327.json"))
errs, posts = [], []


async def sel(page, tid):
    return await page.locator(f'[data-testid="{tid}"]').get_attribute("aria-selected")


async def run(page, k="esc", vw=390):
    page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    page.on("request", lambda r: posts.append({"url": r.url, "h": r.headers.get("x-office-id"), "body": r.post_data}) if r.method == "POST" and "/api/office/cases" in r.url else None)
    await page.set_viewport_size({"width": vw, "height": 844 if vw == 390 else 1080})
    await page.goto(BASE + "/", wait_until="domcontentloaded")
    await page.evaluate("t => { localStorage.clear(); localStorage.setItem('inss_facil_token', JSON.stringify(t)); }", D[k]["token"])
    await page.goto(BASE + "/escritorio", wait_until="domcontentloaded")
    await page.wait_for_selector('[data-testid="office-tab-Serviços"]', timeout=20000)
    # A) cancelar
    await page.click('[data-testid="office-tab-Serviços"]', force=True)
    await page.wait_for_selector('[data-testid="office-cliente-novo"]', timeout=8000)
    await page.click('[data-testid="office-cliente-novo"]', force=True)
    await page.wait_for_timeout(1000)
    print(f"[{k}] A) after novo: clientes-form={await page.locator('[data-testid=clientes-form]').count()} Clientes selected={await sel(page, 'office-tab-Clientes')} focused={await page.evaluate('document.activeElement?.dataset?.testid')}")
    await page.click('[data-testid="clientes-form-cancelar"]', force=True)
    await page.wait_for_timeout(800)
    print(f"[{k}] A) after cancelar: form={await page.locator('[data-testid=clientes-form]').count()} Clientes selected={await sel(page, 'office-tab-Clientes')} Serviços selected={await sel(page, 'office-tab-Serviços')}")
    # B) salvar
    name = f"TEST_Novo Cli {int(time.time()) % 100000}"
    await page.click('[data-testid="office-tab-Serviços"]', force=True)
    await page.wait_for_selector('[data-testid="office-cliente-novo"]', timeout=8000)
    await page.click('[data-testid="office-cliente-novo"]', force=True)
    await page.wait_for_selector('[data-testid="office-client-name"]', timeout=5000)
    await page.fill('[data-testid="office-client-name"]', name)
    await page.fill('[data-testid="office-client-contact"]', "novo@exemplo.com")
    await page.click('[data-testid="office-client-add"]', force=True)
    await page.wait_for_timeout(3000)
    msg = await page.locator('[data-testid="office-msg"]').first.inner_text() if await page.locator('[data-testid="office-msg"]').count() else None
    print(f"[{k}] B) after save: msg={msg} Serviços selected={await sel(page, 'office-tab-Serviços')} trilha={await page.locator('[data-testid=office-casos-trilha]').count()} form={await page.locator('[data-testid=clientes-form]').count()}")
    await page.fill('[data-testid="office-cliente-busca"]', name[:14])
    await page.wait_for_timeout(600)
    lst = await page.locator('[data-testid="office-clientes-lista"]').inner_text()
    print(f"[{k}] B) busca '{name[:14]}': found={name in lst} :: {lst[:120]!r}")
    if vw == 390:
        await page.screenshot(path="/tmp/i335_busca.jpg", quality=40, full_page=False)
    # C) escolher o novo cliente (sem caso) e um serviço -> POST com X-Office-Id
    btn = page.locator('[data-testid="office-clientes-lista"] [role="button"]', has_text=name).first
    await btn.click(force=True)
    await page.wait_for_selector('[data-testid="office-cliente-escolhido"]', timeout=5000)
    await page.locator('[data-testid^="office-familia-"][data-testid$="-abrir"]').first.click(force=True)
    await page.wait_for_timeout(500)
    sv = page.locator('[data-testid^="office-servico-"]').first
    print(f"[{k}] C) servico={await sv.get_attribute('data-testid')}")
    await sv.click(force=True)
    await page.wait_for_timeout(4000)
    print(f"[{k}] C) POSTs /office/cases: {posts}  expected office={D[k]['office_id']}")
    print(f"[{k}] C) url -> {page.url.replace(BASE, '')}")
    real = [x for x in errs if not re.search(r"DevTools|aria-hidden|pointerEvents|shadow|useNativeDriver", x)]
    print(f"[{k}] console errors: {real[:5]}")
    return name
