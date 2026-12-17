import AsyncStorage from "@react-native-async-storage/async-storage";

// "Estou começando" guiado: etapa atual (0 = guia desligado). Fica no aparelho para continuar ao voltar da trilha.
const CHAVE = "guia_inicio_etapa";
export const ETAPAS_GUIA = ["Cadastrar o cliente", "Escolher o serviço", "Seguir a trilha e enviar os documentos", "Conferir e gerar o resultado", "Acompanhar prazos no Calendário"];
export const lerGuia = async () => Number((await AsyncStorage.getItem(CHAVE).catch(() => null)) || 0);
export const gravarGuia = (n: number) => AsyncStorage.setItem(CHAVE, String(n)).catch(() => {});
/** Avança só se o guia estiver exatamente na etapa concluída (não pula nem volta). */
export const concluirEtapa = async (feita: number) => { if ((await lerGuia()) === feita) await gravarGuia(feita + 1); };
