import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dm = (i?: string) => (i ? `${i.slice(8, 10)}/${i.slice(5, 7)}` : "");

/** Contas de luz, água e telefone já pagas: lembra a próxima e pede só a foto da nova. */
export function ContasConsumo({ onFoto, versao }: { onFoto: () => void; versao: number }) {
  const [cs, setCs] = useState<any[]>([]);
  const load = useCallback(() => { api<any>("/office/fornecedores/contas-consumo").then((r) => setCs(r.contas || [])).catch(() => setCs([])); }, []);
  useEffect(() => { load(); }, [load, versao]);
  if (!cs.length) return null;
  return (
    <View style={s.card} testID="contas-consumo">
      <Text style={s.h}>Contas do mês (luz, água, telefone)</Text>
      {cs.map((c) => {
        const esp = c.estado === "aguardando_foto";
        return (
          <View key={c.forn_id} style={s.item} testID={`consumo-${c.forn_id}`}>
            <MaterialCommunityIcons name={c.estado === "lancada" ? "check-circle-outline" : esp ? "camera-outline" : "calendar-month-outline"} size={24} color={c.estado === "lancada" ? colors.success : esp ? colors.warning : colors.muted} />
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={s.t} numberOfLines={1}>{c.fornecedor}</Text>
              <Text style={s.p}>Última {brl(c.ultima.valor)} (venceu {dm(c.ultima.vencimento)}) · média {brl(c.media)}</Text>
              <Text style={[s.p, esp && { color: colors.warning, fontWeight: "700" }]} testID={`consumo-${c.forn_id}-estado`}>
                {c.estado === "lancada" ? `Nova já lançada: ${brl(c.lancada.valor)}, vence ${dm(c.lancada.vencimento)}` : esp ? `A nova vence por volta de ${dm(c.proxima)}: mande a foto` : `Próxima por volta de ${dm(c.proxima)}`}
              </Text>
            </View>
            {esp ? <Pressable testID={`consumo-${c.forn_id}-foto`} onPress={onFoto} style={s.bt} accessibilityRole="button" accessibilityLabel={`Mandar a foto da conta de ${c.fornecedor}`}><Text style={s.btT}>Foto</Text></Pressable> : null}
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  bt: { minHeight: 44, minWidth: 64, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandPrimary },
  btT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
