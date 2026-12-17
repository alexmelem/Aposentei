/** Busca diária do DJEN no celular, mesmo com o app fechado (expo-background-task).
 *  O sistema (Android/iOS) decide o horário exato: roda no máximo 1 vez por dia, com internet. Só no app instalado (não no Expo Go nem na web). */
import { Platform } from "react-native";
import * as BackgroundTask from "expo-background-task";
import * as TaskManager from "expo-task-manager";
import { api, getToken } from "@/src/utils/api";
import { storage } from "@/src/utils/storage";
import { consultarDjenBrasil, janelaBrasilia } from "@/src/utils/djen";

export const TAREFA_DJEN = "aposentei-djen-diario";
const ULTIMA = "aposentei_djen_ultima";
const hojeBr = () => janelaBrasilia(1).dataFim;

/** Faz a busca de todas as OABs do espaço (últimos 3 dias, para cobrir dias sem rodar) e manda ao servidor, que guarda e avisa a equipe. */
export async function buscarDjenAgora(): Promise<{ lidas: number; novas: number }> {
  const d = await api<any>("/office/djen");
  const jan = janelaBrasilia(3);
  let lidas = 0, novas = 0;
  for (const o of d.oabs || []) {
    const itens = await consultarDjenBrasil({ numeroOab: o.numero, ufOab: o.uf, nomeAdvogado: o.apelido || undefined, ...jan });
    lidas += itens.length;
    const r = await api<any>("/office/djen/sincronizar", { method: "POST", body: JSON.stringify({ numero: o.numero, uf: o.uf, itens }) });
    novas += r.novas;
  }
  await storage.setItem(ULTIMA, hojeBr());
  return { lidas, novas };
}

if (Platform.OS !== "web") {
  TaskManager.defineTask(TAREFA_DJEN, async () => {
    try {
      if (!(await getToken())) return BackgroundTask.BackgroundTaskResult.Success;  // sem login, nada a fazer
      if ((await storage.getItem<string | null>(ULTIMA, null)) === hojeBr()) return BackgroundTask.BackgroundTaskResult.Success;  // já rodou hoje
      await buscarDjenAgora();
      return BackgroundTask.BackgroundTaskResult.Success;
    } catch {
      return BackgroundTask.BackgroundTaskResult.Failed;  // o sistema tenta de novo depois
    }
  });
}

/** Liga a busca diária (pede ao sistema a cada ~6 h; a trava acima garante 1 busca por dia). */
export async function ligarDjenDiario(): Promise<"ligado" | "indisponivel" | "web"> {
  if (Platform.OS === "web") return "web";
  const st = await BackgroundTask.getStatusAsync();
  if (st !== BackgroundTask.BackgroundTaskStatus.Available) return "indisponivel";
  if (!(await TaskManager.isTaskRegisteredAsync(TAREFA_DJEN))) {
    await BackgroundTask.registerTaskAsync(TAREFA_DJEN, { minimumInterval: 360 });
  }
  return "ligado";
}

export async function desligarDjenDiario() {
  if (Platform.OS !== "web" && (await TaskManager.isTaskRegisteredAsync(TAREFA_DJEN))) await BackgroundTask.unregisterTaskAsync(TAREFA_DJEN);
}

export async function ultimaBuscaDjen(): Promise<string | null> {
  return storage.getItem<string | null>(ULTIMA, null);
}

const AUTO = "aposentei_djen_auto";
/** "Clique automático": ao abrir o escritório, faz 1 busca por dia sozinho (servidor primeiro; no celular, o próprio aparelho se o servidor não conseguir). */
export const buscaAutoLigada = () => storage.getItem<boolean>(AUTO, true);
export const ligarBuscaAuto = (v: boolean) => storage.setItem(AUTO, v);

const AUTO_DIA = "aposentei_djen_auto_dia";  // tentativa automática do dia (separada da última busca feita)

export async function buscaAutomaticaDoDia(): Promise<boolean> {
  if ((await buscaAutoLigada()) === false) return false;
  const hoje = hojeBr();
  if ((await storage.getItem<string | null>(AUTO_DIA, null)) === hoje || (await storage.getItem<string | null>(ULTIMA, null)) === hoje) return false;
  const d = await api<any>("/office/djen").catch(() => null);
  if (!d?.ativas) return false;  // sem OAB monitorada, nada a buscar
  await storage.setItem(AUTO_DIA, hoje);  // grava antes: dê certo ou não, só 1 tentativa automática por dia
  try {
    await api<any>("/office/djen/coletar", { method: "POST" });
  } catch {
    if (Platform.OS === "web") return false;  // no site, sem o servidor, fica para o botão
    await buscarDjenAgora().catch(() => undefined);
  }
  return true;
}
