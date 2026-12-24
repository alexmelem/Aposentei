import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Faixa do teste grátis no espaço: dias e créditos que restam; acabou o prazo ou os créditos, oferece os planos pagos. */
export function FaixaTeste({ oid }: { oid?: string | null }) {
  const [d, setD] = useState<any>(null);
  const router = useRouter();
  useFocusEffect(useCallback(() => { api<any>("/office/teste-status").then(setD).catch(() => setD(null)); }, [oid]));  // eslint-disable-line react-hooks/exhaustive-deps
  if (!d?.em_teste) return null;
  const acabou = !!d.acabou;
  const prazo = d.dias === 30 ? `${d.dias_restam} dia(s)` : `${d.horas_restam} hora(s)`;
  return (
    <View style={[s.box, acabou && { borderColor: colors.error }]} testID="faixa-teste">
      <MaterialCommunityIcons name={acabou ? "timer-off-outline" : "gift-outline"} size={24} color={acabou ? colors.error : colors.brandPrimary} />
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={s.t}>{acabou ? (d.ativo ? "Os créditos do teste grátis acabaram" : "Seu teste grátis terminou") : `Teste grátis: faltam ${prazo}`}</Text>
        <Text style={s.p}>{acabou ? "Assine um plano para continuar usando todos os serviços. Seus dados ficam guardados." : `${d.creditos_restam} crédito(s) restantes${d.creditos ? ` de ${d.creditos}` : ""} · nada é cobrado no teste`}</Text>
      </View>
      <Pressable onPress={() => router.push("/planos" as any)} style={[s.bt, acabou && { backgroundColor: colors.error }]} testID="faixa-teste-planos" accessibilityRole="button">
        <Text style={s.btT}>{acabou ? "Ver planos" : "Planos"}</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  box: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  bt: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, justifyContent: "center" },
  btT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
});
