/** Lê valor digitado em pt-BR ("1.518,50") ou já em número ("12.5") sem multiplicar por 10: ponto só é milhar quando há vírgula ou grupos de 3 dígitos. */
export function parseNum(t: unknown): number {
  const s = String(t ?? "").trim().replace(/[^\d.,-]/g, "");
  if (!s) return 0;
  if (s.includes(",")) return Number(s.replace(/\./g, "").replace(",", ".")) || 0;
  if (/^-?\d{1,3}(\.\d{3})+$/.test(s)) return Number(s.replace(/\./g, "")) || 0;  // 1.500 = mil e quinhentos
  return Number(s) || 0;
}
