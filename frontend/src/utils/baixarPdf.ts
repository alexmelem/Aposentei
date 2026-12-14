import { Linking } from "react-native";

/** Baixar relatório: o app prepara o arquivo mostrando as etapas; quando fica pronto, o cliente toca em “Abrir” (abre na hora). */
export type Preparo = { url: string; titulo: string; etapa: number; erro?: boolean } | null;

export const ETAPAS = ["Juntando os seus dados", "Montando gráficos e tabelas", "Conferindo regras e documentos", "Pronto para abrir"];

let atual: Preparo = null;
const ouvintes = new Set<(p: Preparo) => void>();
const set = (p: Preparo) => { atual = p; ouvintes.forEach((f) => f(p)); };

export function ouvirPreparo(f: (p: Preparo) => void) {
  ouvintes.add(f);
  f(atual);
  return () => { ouvintes.delete(f); };
}

export async function baixarPdf(endereco: string, titulo = "Relatório") {
  const url = endereco.includes("&p=") ? endereco : `${endereco}${endereco.includes("?") ? "&" : "?"}p=${Date.now()}`;  // cada pedido gera de novo; o “Abrir” usa o mesmo
  set({ url, titulo, etapa: 0 });
  const t1 = setTimeout(() => atual?.url === url && atual.etapa < 1 && set({ ...atual, etapa: 1 }), 1500);
  const t2 = setTimeout(() => atual?.url === url && atual.etapa < 2 && set({ ...atual, etapa: 2 }), 4500);
  try {
    const r = await fetch(url);  // gera e guarda no servidor por alguns minutos: o “Abrir” depois é instantâneo
    if (!r.ok) throw new Error(String(r.status));
    await r.arrayBuffer();
    if (atual?.url === url) set({ ...atual, etapa: 3 });
  } catch {
    if (atual?.url === url) set({ ...atual, erro: true });
  } finally { clearTimeout(t1); clearTimeout(t2); }
}

export function abrirPreparado() {
  if (atual) Linking.openURL(atual.url);
  set(null);
}

export function fecharPreparo() { set(null); }
