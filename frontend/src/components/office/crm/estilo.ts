import { StyleSheet } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type Termos = Record<"pessoa" | "pessoas" | "valor" | "iniciar" | "processo" | "processo_ex" | "caso" | "contratado" | "titulo_funil" | "sub_funil" | "titulo_tarefas" | "sub_tarefas" | "status_ex" | "tarefa_ex", string>;
export const TERMOS_PADRAO: Termos = { pessoa: "Cliente", pessoas: "Clientes", valor: "Honorários", iniciar: "Iniciar trabalho", processo: "Número do processo (CNJ)", processo_ex: "0010423-88.2024.5.02.0001", caso: "Caso/Processo",
  contratado: "Contratado", titulo_funil: "Etapas do atendimento", sub_funil: "Funil de captação e clientes", titulo_tarefas: "Fluxo do escritório",
  sub_tarefas: "Prazos e tarefas da equipe", status_ex: "Ex.: Aguardando assinatura", tarefa_ex: "Ex.: Protocolar contestação" };
type OnTermos = (t: Termos) => void;
export type { OnTermos };

export const money = (v?: number | null) => (v || v === 0 ? `R$ ${Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "");

/** Selo do prazo: "Atrasada", "Vence hoje • 17:00", "Amanhã • 12:00" ou "15/12 • 18:00". */
export function seloPrazo(iso: string, feito?: boolean): { t: string; bg: string; fg: string; icon: string } {
  const d = new Date(iso);
  const hora = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  if (feito) return { t: "Concluída", bg: colors.brandTertiary, fg: colors.success, icon: "check-circle-outline" };
  const hoje = new Date(); hoje.setHours(0, 0, 0, 0);
  const dia = new Date(d); dia.setHours(0, 0, 0, 0);
  const dif = Math.round((dia.getTime() - hoje.getTime()) / 86400000);
  if (dif < 0 || d.getTime() < Date.now()) return { t: `Atrasada • ${d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}`, bg: "#FDECEA", fg: colors.error, icon: "alert" };
  if (dif === 0) return { t: `Vence hoje • ${hora}`, bg: "#FDECEA", fg: colors.error, icon: "alert" };
  if (dif === 1) return { t: `Amanhã • ${hora}`, bg: "#FFF4D6", fg: colors.warning, icon: "calendar-outline" };
  return { t: `${d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })} • ${hora}`, bg: "#FFF4D6", fg: colors.warning, icon: "calendar-outline" };
}

export const cs = StyleSheet.create({
  head: { backgroundColor: colors.surfaceInverse, borderRadius: radius.md, padding: spacing.md, gap: 6, borderBottomWidth: 3, borderBottomColor: colors.accent },
  headT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurfaceInverse },
  headS: { fontSize: fontSize.sm, color: "#C9D3E6" },
  tabs: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, paddingVertical: spacing.xs, flexGrow: 1 },  // abas dividem a linha (cada uma cresce)
  tab: { flexGrow: 1, maxWidth: "100%", justifyContent: "center", flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },  // modelo: abas do mesmo tamanho, contorno azul
  tabOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  tabT: { flexShrink: 1, fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
  tabTOn: { color: colors.onBrandPrimary },
  escolha: { backgroundColor: colors.brandTertiary, borderColor: colors.brandPrimary, borderWidth: 2.5 },  // guia: escolha marcada em azul-gelo (ação é que é azul cheio)
  count: { minWidth: 22, height: 22, borderRadius: 11, paddingHorizontal: 6, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceTertiary },
  countOn: { backgroundColor: colors.accent },
  countT: { fontSize: 13, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.sm, padding: spacing.md + 4, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  nome: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  tag: { paddingHorizontal: spacing.xs, paddingVertical: 4, borderRadius: 6, backgroundColor: colors.surfaceTertiary },
  tagT: { fontSize: 14, fontWeight: "700", color: colors.onSurfaceTertiary },
  badge: { alignSelf: "flex-start", flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: spacing.sm, paddingVertical: 6, borderRadius: 6, backgroundColor: "#FFF4D6" },
  badgeT: { fontSize: 14, fontWeight: "700", color: colors.warning },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 24 },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  b: { fontWeight: "800", color: colors.onSurface },
  sep: { height: 1, backgroundColor: colors.divider, marginVertical: spacing.xs },
  icone: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center" },
  mover: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.xs, marginLeft: "auto" },
  moverT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  fab: { alignSelf: "flex-end", flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 52, paddingHorizontal: spacing.lg, borderRadius: radius.pill,
    backgroundColor: colors.surfaceInverse, borderWidth: 2, borderColor: colors.accent },
  fabT: { fontSize: fontSize.base, fontWeight: "800", color: colors.accent },
  input: { minHeight: 52, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: 4 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, marginTop: 4 },
  chip: { flexGrow: 1, minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.surfaceInverse, borderColor: colors.surfaceInverse },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  chipTOn: { color: colors.onSurfaceInverse },
  modalBg: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", justifyContent: "flex-end" },
  sheet: { maxHeight: "92%", backgroundColor: colors.surfaceSecondary, borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg, overflow: "hidden", width: "100%", maxWidth: "100%", alignSelf: "center" },
  sheetHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, backgroundColor: colors.surfaceInverse, borderBottomWidth: 3, borderBottomColor: colors.accent },
  vazio: { padding: spacing.lg, alignItems: "center", gap: spacing.sm },
  err: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error, lineHeight: 24 },
});
