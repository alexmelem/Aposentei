() => {
  const H = window.innerHeight;
  const bars = [...document.querySelectorAll('[data-testid=barra-inferior],[role=tablist]')].filter(e => { const r = e.getBoundingClientRect(); return r.bottom >= H - 2 && r.height > 40 && r.width > 0; });
  const barTop = bars.length ? Math.min(...bars.map(b => b.getBoundingClientRect().top)) : H;
  const sc = [...document.querySelectorAll('div')].filter(e => { const o = getComputedStyle(e).overflowY; return (o === 'auto' || o === 'scroll') && e.scrollHeight > e.clientHeight + 5 && e.getBoundingClientRect().height > 200; });
  sc.forEach(e => e.scrollTop = e.scrollHeight);
  window.scrollTo(0, document.body.scrollHeight);
  let worst = null;
  const leaves = [...document.querySelectorAll('div,span')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1)).filter(e => !e.closest('[data-testid=barra-inferior]') && !e.closest('[role=tablist]') && !e.closest('[role=dialog]'));
  for (const e of leaves) { const r = e.getBoundingClientRect(); if (r.height > 0 && r.top < H && r.bottom > barTop + 1 && (!worst || r.bottom > worst.b)) worst = { b: Math.round(r.bottom), t: e.innerText.slice(0, 30) }; }
  return { barTop: Math.round(barTop), hiddenBehindBar: worst, nScroll: sc.length };
}
