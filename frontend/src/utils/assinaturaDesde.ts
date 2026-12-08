import { useEffect, useState } from "react";
import { api } from "./api";

let cache: string | null = null;
/** Menor preço mensal da assinatura do consumidor, do mesmo cadastro usado no site. */
export function useAssinaturaDesde(): string {
  const [v, setV] = useState(cache || "");
  useEffect(() => {
    if (cache) return;
    api<any>("/consumidor/ilimitado").then((r) => {
      const m = Math.min(...(r.planos || [r.plano]).map((p: any) => p.tabela_mensal));
      cache = `R$ ${m.toFixed(2).replace(".", ",").replace(",00", "")}/mês`;
      setV(cache);
    }).catch(() => {});
  }, []);
  return v;
}
