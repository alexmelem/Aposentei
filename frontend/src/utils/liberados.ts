import { useEffect, useState } from "react";
import { api } from "@/src/utils/api";

/** O que o perfil do espaço mostra (Gestão do app › Funções por perfil). Serviço do catálogo fora do perfil some das telas e dos menus. */
export type Liberados = { kind: string; catalogo: Set<string>; liberados: Set<string>; modulos: Set<string> };

let cache: { em: number; v: Liberados } | null = null;
let pendente: Promise<Liberados | null> | null = null;

export function carregarLiberados(forcar = false): Promise<Liberados | null> {
  if (!forcar && cache && Date.now() - cache.em < 60000) return Promise.resolve(cache.v);
  if (!pendente) {
    pendente = api<any>("/espaco/liberados")
      .then((r) => {
        const v = { kind: r.kind, catalogo: new Set<string>(r.catalogo || []), liberados: new Set<string>(r.liberados || []), modulos: new Set<string>(r.modulos_desligados || []) };
        cache = { em: Date.now(), v };
        return v;
      })
      .catch(() => null)
      .finally(() => { pendente = null; });
  }
  return pendente;
}

export function useLiberados(ativo = true): Liberados | null {
  const [v, setV] = useState<Liberados | null>(cache?.v ?? null);
  useEffect(() => { if (ativo) carregarLiberados().then((x) => { if (x) setV(x); }); }, [ativo]);
  return v;
}

/** Esconde só o que é do catálogo e não está liberado; funções do app sem serviço no catálogo continuam aparecendo. */
export const servicoOculto = (lib: Liberados | null, ...slugs: (string | undefined)[]) => {
  if (!lib) return false;
  const doCatalogo = slugs.filter((x): x is string => !!x && lib.catalogo.has(x));
  return doCatalogo.length > 0 && !doCatalogo.some((x) => lib.liberados.has(x));
};

export const moduloDesligado = (lib: Liberados | null, id: string) => !!lib?.modulos.has(id);
