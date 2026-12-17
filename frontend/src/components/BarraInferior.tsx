import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";

export type AreaBarra = { id: string; rotulo: string; icone: string; testID?: string };

/** Barra inferior: até 4 áreas fixas; com mais, vira menu rápido que desliza para os lados (ícone e rótulo sempre visíveis). */
export function BarraInferior({ areas, ativa, aoTrocar }: { areas: AreaBarra[]; ativa?: string; aoTrocar: (id: string) => void }) {
  const ins = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const larg = width < 700 ? Math.floor((width - spacing.xs * 2) / 5) : 86;  // celular: cabem 5 inteiros; o resto desliza
  return (
    <View style={[s.barra, { paddingBottom: Math.max(ins.bottom, spacing.xs) }]} accessibilityRole="tablist" testID="barra-inferior">
      <ScrollView horizontal={areas.length > 4} scrollEnabled={areas.length > 4} showsHorizontalScrollIndicator={false} snapToInterval={areas.length > 4 ? larg : undefined} decelerationRate="fast"
        contentContainerStyle={areas.length > 4 ? { paddingHorizontal: spacing.xs, flexGrow: 1, justifyContent: "center" } : { flex: 1 }} style={{ flex: 1 }}>
      {areas.map((a) => {
        const on = a.id === ativa;
        return (
          <Pressable key={a.id} testID={a.testID} onPress={() => aoTrocar(a.id)} style={areas.length > 4 ? [s.itemRol, { width: larg }] : s.item} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={a.rotulo}>
            <MaterialCommunityIcons name={a.icone as any} size={26} color={on ? colors.brandPrimary : colors.muted} />
            <Text style={[s.rotulo, on && s.on]} numberOfLines={1}>{a.rotulo}</Text>
            <View style={[s.traco, !on && { backgroundColor: "transparent" }]} />
          </Pressable>
        );
      })}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  barra: { flexDirection: "row", backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.border, minHeight: 68 },
  item: { flex: 1, alignItems: "center", justifyContent: "center", gap: 2, minHeight: 60 },
  itemRol: { width: 86, alignItems: "center", justifyContent: "center", gap: 2, minHeight: 60 },
  rotulo: { fontSize: 13, fontWeight: "600", color: colors.muted },
  on: { color: colors.brandPrimary, fontWeight: "800" },
  traco: { width: 40, height: 3, borderRadius: 2, backgroundColor: colors.brandPrimary, marginTop: 2 },
});
