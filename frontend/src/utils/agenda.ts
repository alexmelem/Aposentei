import { Alert, Linking, Platform } from "react-native";
import * as Calendar from "expo-calendar/legacy";  // API clássica: funciona também no Expo Go

export type ResultadoAgenda = "salvo" | "negado" | "bloqueado" | "web";

/** Pergunta antes do pedido do sistema: explica o benefício e só então chama a permissão. */
function confirmar(titulo: string, texto: string, sim: string): Promise<boolean> {
  return new Promise((ok) => Alert.alert(titulo, texto, [{ text: "Agora não", style: "cancel", onPress: () => ok(false) }, { text: sim, onPress: () => ok(true) }]));
}

async function permissao(): Promise<"ok" | "negado" | "bloqueado"> {
  const atual = await Calendar.getCalendarPermissionsAsync();
  if (atual.granted) return "ok";
  if (!atual.canAskAgain) return "bloqueado";
  if (!(await confirmar("Salvar no calendário", "Para colocar o prazo no calendário do seu celular, o app precisa de acesso ao calendário. Ele só cria o evento do prazo.", "Continuar"))) return "negado";
  const r = await Calendar.requestCalendarPermissionsAsync();
  return r.granted ? "ok" : r.canAskAgain ? "negado" : "bloqueado";
}

async function calendarioPadrao(): Promise<string> {
  if (Platform.OS === "ios") return (await Calendar.getDefaultCalendarAsync()).id;
  const cals = await Calendar.getCalendarsAsync(Calendar.EntityTypes.EVENT);
  const editavel = cals.find((c) => c.allowsModifications && c.isPrimary) || cals.find((c) => c.allowsModifications);
  if (editavel) return editavel.id;
  return Calendar.createCalendarAsync({ title: "Aposentei! Prazos", color: "#24396B", entityType: Calendar.EntityTypes.EVENT, name: "aposentei-prazos",
    ownerAccount: "personal", accessLevel: Calendar.CalendarAccessLevel.OWNER, source: { isLocalAccount: true, name: "Aposentei!", type: "LOCAL" } as any });
}

/** Cria o prazo do diário como evento de dia inteiro, com lembretes 3 dias e 1 dia antes. */
export async function salvarPrazoNoCalendario(p: { titulo: string; vence: string; notas?: string }): Promise<ResultadoAgenda> {
  if (Platform.OS === "web") return "web";
  const st = await permissao();
  if (st === "bloqueado") {
    Alert.alert("Acesso ao calendário desligado", "Libere o calendário para o Aposentei! nas configurações do celular.", [{ text: "Agora não", style: "cancel" }, { text: "Abrir configurações", onPress: () => Linking.openSettings() }]);
    return "bloqueado";
  }
  if (st === "negado") return "negado";
  const [a, m, d] = p.vence.split("-").map(Number);
  // dia inteiro: o Android espera de meia-noite a meia-noite em UTC; o iPhone usa o dia local
  const ini = Platform.OS === "android" ? new Date(Date.UTC(a, m - 1, d)) : new Date(a, m - 1, d, 0, 0, 0);
  await Calendar.createEventAsync(await calendarioPadrao(), {
    title: p.titulo, notes: p.notas, startDate: ini, endDate: new Date(ini.getTime() + 24 * 60 * 60 * 1000), allDay: true, timeZone: Platform.OS === "android" ? "UTC" : undefined,
    alarms: [{ relativeOffset: -3 * 24 * 60 }, { relativeOffset: -24 * 60 }],
  });
  return "salvo";
}
