# Iter335: cabeçalho da trilha (consumidor logado e /trilha do escritório), sem 2ª faixa de marca; home do consumidor não rola sozinha; visitante
import json, re
BASE = "https://inss-facil-1--5mquyybl.preview.emergentagent.com"
D = json.load(open("/tmp/ui_iter327.json"))
errs = []
HDR = """() => { const h = document.querySelector('[role="heading"]') || document.querySelector('[aria-level]');
  const spans = h ? [...h.querySelectorAll('span, div')].map(e => ({t: e.textContent, c: getComputedStyle(e).color})).filter(x => x.t === 'EI!') : [];
  let maxTop = 0; document.querySelectorAll('div').forEach(e => { if (e.scrollTop > maxTop) maxTop = e.scrollTop; });
  const body = document.body.innerText;
  const rx = (s) => (body.match(new RegExp(s, 'g')) || []).length;
  const cat = [...document.querySelectorAll('div[dir="auto"]')].find(e => /Serviços por área/.test(e.textContent) && e.children.length === 0);
  return {hdr: h ? h.textContent : null, ei: spans.map(x => x.c), entrar: /Entrar no sistema/.test(body), aposenteiCount: rx('APOSENTEI!') + rx('APOSENT\\\\s*EI!'), maxScrollTop: maxTop, winY: window.scrollY,
          catalogoTop: cat ? Math.round(cat.getBoundingClientRect().top) : null, top80: body.trim().slice(0, 90).replace(/\\n+/g, ' | ')}; }"""


async def go(page, tok, path, vw, label, shot=False):
    await page.set_viewport_size({"width": vw, "height": 844 if vw == 390 else 1080})
    await page.goto(BASE + "/", wait_until="domcontentloaded")
    await page.evaluate("t => { localStorage.clear(); if (t) localStorage.setItem('inss_facil_token', JSON.stringify(t)); else localStorage.setItem('perfil_visitante', 'consumidor'); }", tok)
    n0 = len(errs)
    await page.goto(BASE + path, wait_until="domcontentloaded")
    await page.wait_for_timeout(7000)
    r = await page.evaluate(HDR)
    real = [x for x in errs[n0:] if not re.search(r"DevTools|aria-hidden|pointerEvents|shadow|useNativeDriver|401", x)]
    print(f"[{label} {vw}] {path} url={page.url.replace(BASE, '')} -> {r}  console={real[:3]}")
    if shot:
        await page.screenshot(path=f"/tmp/i335_{label}_{vw}.jpg", quality=40, full_page=False)


async def run(page):
    page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:200]))
    e = D["esc"]
    tr = f"/trilha?caso={e['case_id']}&perfil=escritorio_advogado&servico=leitura-cnis-e-vinculos"
    await go(page, D["cons"]["token"], "/", 390, "cons", True)
    await go(page, D["cons"]["token"], "/", 1920, "cons", True)
    await go(page, e["token"], tr, 390, "esc")
    await go(page, e["token"], tr, 1920, "esc")
    await go(page, None, "/", 390, "visit", True)
    await go(page, None, "/trilha", 390, "visit")
