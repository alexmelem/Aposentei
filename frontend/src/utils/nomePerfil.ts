/** Nome comercial de cada perfil profissional. Ao lado do logo, mostra só a diferença (o logo já diz "Aposentei!"). */
export const SUFIXO_PERFIL: Record<string, string> = { escritorio: "Jurídico", contabil: "Contador", empresa: "Empresa" };
export const nomePerfil = (p?: string | null) => (p && SUFIXO_PERFIL[p] ? `Aposentei! ${SUFIXO_PERFIL[p]}` : "Aposentei!");
