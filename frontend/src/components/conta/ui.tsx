import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export const brl = (v?: number | null) => (v || v === 0 ? Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "—");
const dig = (t: string) => (t || "").replace(/\D/g, "");
export const mascara = {
  doc: (t: string) => {
    const d = dig(t).slice(0, 14);
    return d.length <= 11 ? d.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2")
      : d.replace(/^(\d{2})(\d)/, "$1.$2").replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1/$2").replace(/(\d{4})(\d)/, "$1-$2");
  },
  fone: (t: string) => { const d = dig(t).slice(0, 11); return d.replace(/^(\d{2})(\d)/, "($1) $2").replace(/(\d{4,5})(\d{4})$/, "$1-$2"); },
  cep: (t: string) => dig(t).slice(0, 8).replace(/^(\d{5})(\d)/, "$1-$2"),
  data: (t: string) => dig(t).slice(0, 8).replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2})\/(\d{2})(\d)/, "$1/$2/$3"),
};
/** "1.234,56", "1234,56" e "1234.56" viram 1234.56 */
export const num = (t: string) => { const x = (t || "").trim(); if (!x) return null; const v = Number(x.includes(",") ? x.replace(/\./g, "").replace(",", ".") : x); return Number.isFinite(v) ? v : null; };
export const isoDe = (b: string) => {
  const m = (b || "").match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (!m) return null;
  const d = new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]));
  return d.getDate() === Number(m[1]) && d.getMonth() === Number(m[2]) - 1 ? `${m[3]}-${m[2]}-${m[1]}` : null;
};
export const erroTexto = (e: any, padrao = "Não foi possível concluir agora. Tente de novo.") => {
  const m = String(e?.message || "").replace(/^"|"$/g, "");
  const f = m.match(/"texto":\s*"([^"]+)"/);
  if (!f && m.includes('"loc"')) return "Confira os campos do formulário.";
  return f ? f[1] : m && m.length < 160 && !/^[a-z_]+$/.test(m) && !m.startsWith("{") ? m : padrao;
};

export function Campo({ rot, v, set, id, ph, teclado, seguro, flex }: { rot: string; v: string; set: (t: string) => void; id: string; ph?: string; teclado?: any; seguro?: boolean; flex?: boolean }) {
  return (
    <View style={[{ gap: 4 }, flex ? { flexGrow: 1, flexBasis: 140 } : null]}>
      <Text style={ui.label}>{rot}</Text>
      <TextInput testID={id} value={v} onChangeText={set} placeholder={ph} placeholderTextColor={colors.muted} keyboardType={teclado} secureTextEntry={seguro} autoCapitalize="none" style={ui.input} />
    </View>
  );
}

export function Opcoes({ itens, valor, set, id }: { itens: [string, string][]; valor: string; set: (v: string) => void; id: string }) {
  return (
    <View style={ui.wrap}>
      {itens.map(([k, l]) => { const on = k === valor; return (
        <Pressable key={k} testID={`${id}-${k}`} onPress={() => set(k)} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} style={[ui.chip, on && ui.chipOn]}>
          <Text style={[ui.chipT, on && { color: colors.brandPrimary, fontWeight: "800" }]}>{l}</Text>
        </Pressable>); })}
    </View>
  );
}

const COR: Record<string, string> = { CONFIRMED: colors.success, RECEIVED: colors.success, RECEIVED_IN_CASH: colors.success, DONE: colors.success, APPROVED: colors.success,
  PENDING: colors.warning, AWAITING_APPROVAL: colors.warning, BANK_PROCESSING: colors.warning, AWAITING_RISK_ANALYSIS: colors.warning,
  OVERDUE: colors.error, FAILED: colors.error, REJECTED: colors.error, CANCELLED: colors.error, REFUNDED: colors.muted };
const NOME: Record<string, string> = { CONFIRMED: "Confirmado", RECEIVED: "Recebido", RECEIVED_IN_CASH: "Recebido", DONE: "Concluída", APPROVED: "Aprovada", PENDING: "Pendente",
  AWAITING_APPROVAL: "Aguardando", BANK_PROCESSING: "Processando", AWAITING_RISK_ANALYSIS: "Em análise", OVERDUE: "Vencida", FAILED: "Falhou", REJECTED: "Recusada", CANCELLED: "Cancelada", REFUNDED: "Estornada" };
export function Selo({ st }: { st?: string }) {
  const c = COR[st || ""] || colors.muted;
  return <Text style={[ui.selo, { color: c, borderColor: c }]}>{NOME[st || ""] || st || "—"}</Text>;
}

export const ui = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  label: { fontSize: 13, fontWeight: "700", color: colors.onSurface },
  err: { color: colors.error, fontWeight: "700" },
  ok: { color: colors.success, fontWeight: "700" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, backgroundColor: colors.surface },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface },
  selo: { fontSize: 12, fontWeight: "800", borderWidth: 1, borderRadius: 12, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  saldo: { fontSize: 30, fontWeight: "900", color: colors.brandPrimary },
  codigo: { fontSize: 13, color: colors.onSurface, backgroundColor: colors.surfaceTertiary, padding: spacing.sm, borderRadius: radius.sm },
});
