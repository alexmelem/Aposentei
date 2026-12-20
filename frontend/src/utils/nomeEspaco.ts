/** Área profissional pelo perfil (Empresa, Contabilidade ou Escritório), já com a preposição certa. */
const NOME = (p?: string | null) => (p === "empresa" ? "Empresa" : p === "contabil" ? "Contabilidade" : "Escritório");
export const aoEspaco = (p?: string | null) => (NOME(p) === "Escritório" ? "ao Escritório" : `à ${NOME(p)}`);
export const noEspaco = (p?: string | null) => (NOME(p) === "Escritório" ? "no Escritório" : `na ${NOME(p)}`);
