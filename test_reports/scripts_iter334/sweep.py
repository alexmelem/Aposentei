# Iter334: varredura visual/erros por perfil (usar via exec no browser_automation)
import json, re

BASE = "https://inss-facil-1--5mquyybl.preview.emergentagent.com"
CHECK_JS = r"""() => {
 const W = window.innerWidth;
 const body = (document.body.innerText || "");
 let hdr = null;
 for (const e of document.querySelectorAll('div')) { const r = e.getBoundingClientRect();
   if (r.top > -2 && r.top < 6 && r.width >= W - 4 && r.height >= 40 && r.height < 220) { const cs = getComputedStyle(e);
     if (cs.backgroundColor === 'rgb(27, 42, 68)') { hdr = {h: Math.round(r.height), bb: cs.borderBottomColor, bbw: cs.borderBottomWidth}; break; } } }
 let n = document.elementFromPoint(W / 2, 25), topBg = null;
 while (n) { const c = getComputedStyle(n).backgroundColor; if (c && c !== 'rgba(0, 0, 0, 0)') { topBg = c; break; } n = n.parentElement; }
 const over = [];
 document.querySelectorAll('div[dir="auto"]').forEach(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
   if (r.width > 0 && r.height > 0 && r.right > W + 2 && r.left < W && cs.visibility !== 'hidden' && over.length < 3) over.push((e.innerText || '').slice(0, 40)); });
 const sw = document.documentElement.scrollWidth;
 const err = (body.match(/Something went wrong|Unmatched Route|This screen doesn't exist|Uncaught|Erro inesperado|não foi possível carregar|Network request failed/i) || [null])[0];
 return {url: location.pathname + location.search, hdr, topBg, over, sw, err, len: body.trim().length, title: body.trim().slice(0, 70).replace(/\n+/g, ' | ')};
}"""


async def sweep(page, token, routes, label, extra_ls=None, shots=()):
    await page.set_viewport_size({"width": 390, "height": 844})
    cur = {"r": None}
    cons, apis = {}, {}
    page.on("console", lambda m: cons.setdefault(cur["r"], []).append(m.text[:160]) if m.type == "error" else None)
    page.on("pageerror", lambda e: cons.setdefault(cur["r"], []).append("PAGEERROR " + str(e)[:160]))
    page.on("response", lambda r: apis.setdefault(cur["r"], []).append(f"{r.status} {r.request.method} {r.url.split('/api')[1][:70]}") if "/api/" in r.url and r.status >= 400 else None)
    await page.goto(BASE + "/", wait_until="domcontentloaded")
    await page.evaluate("([t, ex]) => { localStorage.clear(); if (t) localStorage.setItem('inss_facil_token', JSON.stringify(t)); if (ex) for (const k in ex) localStorage.setItem(k, ex[k]); }", [token, extra_ls or {}])
    out = []
    for r in routes:
        cur["r"] = r
        try:
            await page.goto(BASE + r, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(3800)
            res = await page.evaluate(CHECK_JS)
        except Exception as e:
            res = {"url": "?", "exc": str(e)[:100]}
        res["route"] = r
        c = [x for x in cons.get(r, []) if not re.search(r"401|Download the React DevTools|aria-hidden|props.pointerEvents|shadow\*|textShadow|useNativeDriver", x)]
        a = [x for x in apis.get(r, []) if not (token is None and x.startswith("401"))]
        flags = []
        if res.get("exc"): flags.append("EXC")
        if res.get("err"): flags.append("ERRTXT:" + res["err"])
        if res.get("len", 1) < 15: flags.append("BLANK")
        if not res.get("hdr"): flags.append("NOHDR(top=" + str(res.get("topBg")) + ")")
        elif res["hdr"]["bb"] != "rgb(242, 194, 48)": flags.append("HDR-NO-YELLOW")
        if res.get("over"): flags.append("OVERFLOW:" + "/".join(res["over"]))
        if res.get("sw", 390) > 392: flags.append(f"HSCROLL{res['sw']}")
        if c: flags.append("CONSOLE:" + " || ".join(c[:2]))
        if a: flags.append("API:" + " ; ".join(sorted(set(a))[:4]))
        print(f"[{label}] {r} -> {res.get('url')} | {' '.join(flags) or 'OK'} | {res.get('title', '')[:60]}")
        if r in shots:
            await page.screenshot(path=f"/tmp/i334_{label}_{r.strip('/').replace('/', '_') or 'home'}.jpg", quality=40, full_page=False)
        out.append(res)
    return out


CORE = ["/", "/meu-caso", "/documentos", "/ppp", "/profile"]
COMMON = ["/analysis", "/assistente-ia", "/billing", "/bpc", "/checklist", "/cnis", "/conferencia", "/consultas", "/contact", "/debit",
          "/declarations", "/documents", "/estornos", "/familia", "/fill-data", "/fontes", "/govbr", "/gratis", "/guia", "/help",
          "/ilimitado", "/levar-advogado", "/minhas-funcoes", "/notifications", "/painel-caso", "/parceiro", "/perfil-inicial",
          "/periodos", "/pin-config", "/planejamento", "/planos", "/referral", "/registro", "/rescission", "/salarios", "/support",
          "/testimonial", "/trilha", "/voice", "/assinar-loja", "/consentimento-ia", "/complete-phone", "/triage", "/quiz", "/result", "/adhesion"]
OFFICE = ["/escritorio", "/office-assinaturas", "/office-empresa", "/office-tools", "/office-transferencia", "/folha"]
ADMIN = ["/admin", "/admin/base-curada", "/admin/calibracao", "/admin/canais", "/admin/curadoria", "/admin/custos-ia", "/admin/estornos",
         "/admin/integrity", "/admin/normas", "/admin/qualidade-ia", "/admin/settings", "/admin/teste-links", "/admin/textos-servicos", "/choose-profile"]
TOKS = json.load(open("/tmp/toks.json"))


async def office_tabs(page, label, cons=None):
    # percorre barra inferior e sub-abas do /escritorio, depois Ajustes
    bad = []
    page.on("response", lambda r: bad.append(f"{r.status} {r.url.split('/api')[1][:60]}") if "/api/" in r.url and r.status >= 400 else None)
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    await page.goto(BASE + "/escritorio", wait_until="domcontentloaded"); await page.wait_for_timeout(5000)
    tabs = await page.evaluate("() => Array.from(document.querySelectorAll('[data-testid^=\"office-tab-\"]')).map(e => e.getAttribute('data-testid'))")
    print(f"[{label}] tabs:", tabs)
    for t in tabs + ["office-ajustes"]:
        bad.clear(); errs.clear()
        await page.click(f'[data-testid="{t}"]', force=True); await page.wait_for_timeout(2500)
        subs = await page.evaluate("() => Array.from(document.querySelectorAll('[data-testid^=\"office-sub-\"]')).map(e => e.getAttribute('data-testid'))")
        for s in (subs or [None]):
            if s:
                bad.clear(); errs.clear()
                await page.click(f'[data-testid="{s}"]', force=True); await page.wait_for_timeout(2500)
            res = await page.evaluate(CHECK_JS)
            fl = []
            if not res.get("hdr"): fl.append("NOHDR")
            if res.get("err"): fl.append("ERRTXT:" + res["err"])
            if res.get("over"): fl.append("OVERFLOW:" + "/".join(res["over"]))
            if res.get("sw", 390) > 392: fl.append(f"HSCROLL{res['sw']}")
            if bad: fl.append("API:" + " ; ".join(sorted(set(bad))[:4]))
            if errs: fl.append("PAGEERR:" + errs[0])
            body = await page.evaluate("() => document.body.innerText.slice(0, 4000)")
            m = re.search(r"Something went wrong|Erro ao carregar|Não foi possível[^\n]{0,50}|ERR-[A-Z0-9-]+", body)
            if m: fl.append("TXT:" + m.group(0))
            print(f"[{label}] {t} / {s} | {' '.join(fl) or 'OK'}")
            await page.screenshot(path=f"/tmp/i334_{label}_{t}_{s}.jpg", quality=40, full_page=False)
