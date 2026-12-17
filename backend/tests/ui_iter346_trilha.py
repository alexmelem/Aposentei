# Iter346 UI helper (for browser_automation): trilha etapas 1-7 dentro do cartão. Usado como referência; o script é colado no browser_automation.
import json

async def checar_trilha(page, tag):
    res = {}
    sel = lambda t: page.locator(f'[data-testid^="etapa-{t}"]').first
    res["abrir_antigos"] = await page.locator('[data-testid^="trilha-abrir-"]').count()
    for et in ["periodos", "salarios", "painel", "planejamento"]:
        await sel(et).click(force=True)
        await page.wait_for_timeout(2500)
        v = await page.locator(f'[data-testid="trilha-vista-{et}"]').count()
        atual = await page.locator(f'[data-testid="etapa-{et}-atual"]').count()
        vb = await page.locator('[data-testid="etapa-vista-voltar"]').count()
        av = await page.locator('[data-testid="etapa-vista-avancar"]').count()
        others = await page.locator('[data-testid^="trilha-vista-"]').count()
        res[et] = dict(vista=v, atual=atual, voltar=vb, avancar=av, vistas_total=others)
    return res
