import { StyleSheet } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const hhmm = (m: number) => `${String(Math.floor(Math.abs(m) / 60)).padStart(2, "0")}:${String(Math.abs(m) % 60).padStart(2, "0")}`;
export const dm = (i: string) => `${i.slice(8, 10)}/${i.slice(5, 7)}`;
export const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
export const moverMes = (comp: string, n: number) => { const [y, m] = comp.split("-").map(Number); const x = new Date(y, m - 1 + n, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };
export const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
export const SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];
/** "1.234,56", "1234,56" ou "99.90" viram número. */
export const numBR = (t: string) => { const c = String(t || "").trim(); const n = c.includes(",") ? c.replace(/\./g, "").replace(",", ".") : /\.\d{1,2}$/.test(c) ? c : c.replace(/\./g, ""); const v = parseFloat(n); return isFinite(v) ? v : NaN; };
export const dmyToIso = (v: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(v) ? v.split("/").reverse().join("-") : null);
export const isoToDmy = (v?: string | null) => (v && /^\d{4}-\d{2}-\d{2}$/.test(v) ? v.split("-").reverse().join("/") : "");

export const ps = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, alignItems: "center" },
  between: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: spacing.sm },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, borderTopWidth: 1, borderTopColor: colors.divider, paddingVertical: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, justifyContent: "center", backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  chipTOn: { color: colors.onBrand },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { color: colors.onBrand, fontWeight: "800", fontSize: fontSize.base },
  ghost: { minHeight: 44, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  ghostT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  lbl: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "700", marginTop: spacing.xs },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface, fontSize: fontSize.base },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  tile: { flexGrow: 1, minWidth: 96, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary, gap: 2 },
  tileL: { fontSize: 12, color: colors.muted },
  tileV: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
});
