/** Meses -> "1 ano e 3 meses" (singular/plural certo). */
export function anosMeses(m: number): string {
  const a = Math.floor(m / 12), r = m % 12;
  return `${a} ${a === 1 ? "ano" : "anos"} e ${r} ${r === 1 ? "mês" : "meses"}`;
}
