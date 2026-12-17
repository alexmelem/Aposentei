/** Serviço tocado no catálogo das integrações: a tela da integração abre já nesse serviço (uma vez). */
let alvo = "";
export const definirAlvo = (id: string) => { alvo = id; };
export const tomarAlvo = (prefixo: string) => {
  if (!alvo.startsWith(prefixo)) return "";
  const x = alvo.slice(prefixo.length);
  alvo = "";
  return x;
};
