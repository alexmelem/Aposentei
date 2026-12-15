/** Consulta ao DJEN (API pública do CNJ) feita do próprio aparelho, que está no Brasil: o CNJ recusa servidores de fora.
 *  Duas buscas (OAB + UF e nome do advogado), sem siglaTribunal (todos os tribunais), 50 por página e 500 ms entre chamadas;
 *  o resultado é unido pelo hash/id e enviado ao backend, que guarda e evita repetir. */
export type PublicacaoDJEN = {
  id: number | string; hash?: string; numero_processo?: string; numeroprocessocommascara?: string; siglaTribunal?: string; nomeOrgao?: string;
  tipoComunicacao?: string; data_disponibilizacao?: string; texto?: string; link?: string;
};

const BASE = "https://comunicaapi.pje.jus.br/api/v1/comunicacao";
const POR_PAGINA = 50;
const MAX_PAGINAS = 20;
const dormir = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function paginado(params: Record<string, string>): Promise<PublicacaoDJEN[]> {
  const out: PublicacaoDJEN[] = [];
  for (let pagina = 1; pagina <= MAX_PAGINAS; pagina++) {
    const q = new URLSearchParams({ ...params, pagina: String(pagina), itensPorPagina: String(POR_PAGINA) });
    const r = await fetch(`${BASE}?${q.toString()}`, { headers: { Accept: "application/json" } });
    if (r.status === 429) { await dormir(2000); pagina--; continue; }
    if (!r.ok) throw new Error(r.status === 403 ? "O DJEN recusou a consulta desta rede. Tente pelo celular com internet no Brasil." : `O DJEN não respondeu agora (código ${r.status}).`);
    const j = await r.json();
    const itens: PublicacaoDJEN[] = j.items || [];
    out.push(...itens);
    if (itens.length < POR_PAGINA || out.length >= (j.count || 0)) break;
    await dormir(500);
  }
  return out;
}

export async function consultarDjenBrasil(f: { numeroOab?: string; ufOab?: string; nomeAdvogado?: string; dataInicio: string; dataFim: string }) {
  const unicos = new Map<string, PublicacaoDJEN>();
  const base = { dataDisponibilizacaoInicio: f.dataInicio, dataDisponibilizacaoFim: f.dataFim };  // sem siglaTribunal = Brasil todo
  if (f.numeroOab && f.ufOab) {
    for (const i of await paginado({ ...base, numeroOab: f.numeroOab.replace(/\D/g, ""), ufOab: f.ufOab.toUpperCase().trim() })) unicos.set(i.hash || String(i.id), i);
  }
  if (f.nomeAdvogado?.trim()) {
    if (unicos.size) await dormir(500);
    for (const i of await paginado({ ...base, nomeAdvogado: f.nomeAdvogado.trim() })) unicos.set(i.hash || String(i.id), i);
  }
  return Array.from(unicos.values());
}

/** Datas no fuso de Brasília (AAAA-MM-DD): de N dias atrás até hoje. */
export function janelaBrasilia(dias: number) {
  const fmt = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  const hoje = new Date();
  return { dataInicio: fmt(new Date(hoje.getTime() - (dias - 1) * 86400000)), dataFim: fmt(hoje) };
}
