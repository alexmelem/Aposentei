/** Perfil profissional da conta (escritório, contábil ou empresa) ou null para o consumidor. */
export function perfilProf(user: any): "escritorio" | "contabil" | "empresa" | null {
  const p = user?.perfil_inicial === "membro" ? "escritorio" : user?.perfil_inicial;
  return ["escritorio", "contabil", "empresa"].includes(p) ? p : null;
}

/** Vitrine do consumidor; no perfil profissional, sem os serviços que ele já tem de forma semelhante. */
export function catalogoConsumidor(user: any): string {
  const p = perfilProf(user);
  return `/catalogo?perfil=consumidor${p ? `&para=${p}` : ""}`;
}
