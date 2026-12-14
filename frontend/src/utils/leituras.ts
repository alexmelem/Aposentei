import { api } from "@/src/utils/api";

/** Leituras de documento em segundo plano: o cliente segue usando o app e o aviso aparece quando terminar. */
export type Leitura = { docId: string; nome: string; status: "lendo" | "pronto" | "erro"; problema?: { titulo: string; texto: string; dica?: string | null } | null; notice?: string | null };

let fila: Leitura[] = [];
const ouvintes = new Set<(l: Leitura[]) => void>();
const aoTerminar = new Set<(l: Leitura) => void>();
let timer: any = null;

const avisar = () => ouvintes.forEach((f) => f([...fila]));

async function checar() {
  timer = null;
  for (const l of fila.filter((x) => x.status === "lendo")) {
    try {
      const r = await api<any>(`/documents/${l.docId}/leitura`);
      if (r.status !== "lendo") {
        Object.assign(l, { status: r.status === "erro" ? "erro" : "pronto", nome: r.nome || l.nome, problema: r.problema, notice: r.notice });
        aoTerminar.forEach((f) => f(l));
      }
    } catch {}
  }
  avisar();
  if (fila.some((x) => x.status === "lendo")) timer = setTimeout(checar, 4000);
}

/** Envia o documento para ler em segundo plano (responde na hora). */
export async function lerEmFundo(docId: string, nome: string) {
  await api(`/documents/${docId}/analyze-fundo`, { method: "POST" });
  fila = [...fila.filter((x) => x.docId !== docId), { docId, nome, status: "lendo" }];
  avisar();
  if (!timer) timer = setTimeout(checar, 3000);
}

export function dispensar(docId: string) {
  fila = fila.filter((x) => x.docId !== docId);
  avisar();
}

export function ouvirLeituras(f: (l: Leitura[]) => void) {
  ouvintes.add(f);
  f([...fila]);
  return () => { ouvintes.delete(f); };
}

/** Chamado quando uma leitura termina (para a tela recarregar a lista). */
export function aoTerminarLeitura(f: (l: Leitura) => void) {
  aoTerminar.add(f);
  return () => { aoTerminar.delete(f); };
}
