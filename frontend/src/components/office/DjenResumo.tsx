import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { buscaAutomaticaDoDia } from "@/src/utils/djenTarefa";

const ouvintes = new Set<() => void>();
/** Chamado depois de uma busca no DJEN: a faixa recarrega o número sem trocar de aba. */
export const avisarDjenMudou = () => ouvintes.forEach((f) => f());
const plural = (n: number) => (n === 1 ? "1 publicação nova no diário hoje" : `${n} publicações novas no diário hoje`);

/** Faixa no Início do escritório: publicações do DJEN que chegaram hoje, com um toque para ver. */
export function DjenResumo({ onVer }: { onVer: () => void }) {
  const [n, setN] = useState<number | null>(null);
  const load = useCallback(() => { api<any>("/office/djen").then((d) => setN(d.ativas ? d.novas_hoje || 0 : null)).catch(() => setN(null)); }, []);
  useFocusEffect(load);
  useEffect(() => { ouvintes.add(load); return () => { ouvintes.delete(load); }; }, [load]);
  useEffect(() => { buscaAutomaticaDoDia().then((feita) => { if (feita) avisarDjenMudou(); }).catch(() => undefined); }, []);  // clique automático do dia
  if (n === null) return null;
  return (
    <Pressable onPress={onVer} style={[s.box, n > 0 && s.boxNova]} accessibilityRole="button" testID="djen-resumo"
      accessibilityLabel={n ? `${n} publicações novas do diário hoje. Ver publicações` : "Nenhuma publicação nova do diário hoje. Ver publicações"}>
      <MaterialCommunityIcons name="gavel" size={24} color={n ? colors.onBrandPrimary : colors.brandPrimary} />
      <View style={{ flex: 1, minWidth: 0 }}>
        <Text style={[s.t, n > 0 && { color: colors.onBrandPrimary }]} testID="djen-resumo-texto">
          {n ? plural(n) : "Nenhuma publicação nova no diário hoje"}
        </Text>
        <Text style={[s.p, n > 0 && { color: colors.onBrandPrimary }]}>Toque para ver as publicações do DJEN</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={24} color={n ? colors.onBrandPrimary : colors.muted} />
    </Pressable>
  );
}

const s = StyleSheet.create({
  box: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  boxNova: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
});
