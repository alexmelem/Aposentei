# Playwright helper snippets (iter306): login + trilha-coluna inner scroll checks. Pasted into browser_automation.
JS_INFO = """() => {
  const c = document.querySelector('[data-testid="trilha-coluna"]');
  const r = (id) => { const e = document.querySelector(`[data-testid="${id}"]`); if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom)]; };
  let s = c.parentElement; while (s && getComputedStyle(s).overflowY !== 'auto') s = s.parentElement;
  const cs = getComputedStyle(c); const cb = c.getBoundingClientRect();
  const t = document.querySelector('[data-testid="trilha-servico-selecionado"]');
  return {pos: cs.position, top: cs.top, maxH: cs.maxHeight, ovY: cs.overflowY, rect: [Math.round(cb.top), Math.round(cb.bottom), Math.round(cb.left), Math.round(cb.width)],
    cScroll: c.scrollTop, cSH: c.scrollHeight, cCH: c.clientHeight, outer: s ? s.scrollTop : null, outerMax: s ? s.scrollHeight - s.clientHeight : null,
    titulo: r('trilha-servico-selecionado'), etapas: r('etapas-indicador'), cont: r('trilha-btn-continuar-meio'),
    tituloTxt: t ? t.innerText.slice(0, 70).replace(/\\n/g, ' | ') : null, vh: innerHeight, docSW: document.documentElement.scrollWidth };
}"""
