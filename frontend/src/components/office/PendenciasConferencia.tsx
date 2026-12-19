import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** Início do escritório: quantas pendências a conferência do extrato com nota ainda tem (mês anterior e atual). */
export function PendenciasConferencia() {
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { api<any>("/office/conferencia-nf/resumo").then(setD).catch(() => setD(null)); }, []);
  useEffect(() => { load(); }, [load]);
  if (!d?.meses) return null;
  const tot = d.meses.reduce((a: number, m: any) => a + m.pendencias, 0);
  return (
    <Pressable testID="inicio-pendencias-conferencia" onPress={() => router.push("/conferencia-nf" as any)} accessibilityRole="button"
      style={({ pressed }) => [s.card, { borderColor: tot ? colors.warning : colors.border }, pressed && { opacity: 0.85 }]}>
      <MaterialCommunityIcons name={tot ? "file-alert-outline" : "file-check-outline"} size={26} color={tot ? colors.warning : colors.success} />
      <View style={{ flex: 1, minWidth: 0 }}>
        <Text style={s.t}>{tot ? `${tot} pendência(s) na conferência com nota` : "Conferência com nota em dia"}</Text>
        {d.meses.map((m: any) => (
          <Text key={m.mes} style={s.p} testID={`inicio-pend-${m.mes}`}>
            {MES[Number(m.mes.slice(5)) - 1]}: {m.pendencias ? [m.sem_nota && `${m.sem_nota} recebimento(s) sem nota`, m.nota_sem_entrada && `${m.nota_sem_entrada} nota(s) sem recebimento`, m.fornecedor_sem_nota && `${m.fornecedor_sem_nota} fornecedor(es) sem nota`].filter(Boolean).join(" · ") : "tudo conferido"}
          </Text>
        ))}
      </View>
      <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
    </Pressable>
  );
}

const s = StyleSheet.create({
  card: { minHeight: 56, flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, backgroundColor: colors.surface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
});
