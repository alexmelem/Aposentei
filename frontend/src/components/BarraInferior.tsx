import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";

export type AreaBarra = { id: string; rotulo: string; icone: string; testID?: string };

/** Guia de telas, faixa 5: barra inferior fixa com no máximo quatro áreas, ícone e rótulo sempre visíveis. */
export function BarraInferior({ areas, ativa, aoTrocar }: { areas: AreaBarra[]; ativa?: string; aoTrocar: (id: string) => void }) {
  const ins = useSafeAreaInsets();
  return (
    <View style={[s.barra, { paddingBottom: Math.max(ins.bottom, spacing.xs) }]} accessibilityRole="tablist" testID="barra-inferior">
      {areas.slice(0, 4).map((a) => {
        const on = a.id === ativa;
        return (
          <Pressable key={a.id} testID={a.testID} onPress={() => aoTrocar(a.id)} style={s.item} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={a.rotulo}>
            <MaterialCommunityIcons name={a.icone as any} size={26} color={on ? colors.brandPrimary : colors.muted} />
            <Text style={[s.rotulo, on && s.on]} numberOfLines={1}>{a.rotulo}</Text>
            <View style={[s.traco, !on && { backgroundColor: "transparent" }]} />
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  barra: { flexDirection: "row", backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.border, minHeight: 68 },
  item: { flex: 1, alignItems: "center", justifyContent: "center", gap: 2, minHeight: 60 },
  rotulo: { fontSize: 13, fontWeight: "600", color: colors.muted },
  on: { color: colors.brandPrimary, fontWeight: "800" },
  traco: { width: 40, height: 3, borderRadius: 2, backgroundColor: colors.brandPrimary, marginTop: 2 },
});
