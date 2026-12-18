import { useEffect, useRef } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";

export type AreaBarra = { id: string; rotulo: string; icone: string; testID?: string; destaque?: boolean };

/** Barra inferior: até 4 áreas fixas; com mais, vira menu rápido que desliza para os lados (ícone e rótulo sempre visíveis). */
export function BarraInferior({ areas, ativa, aoTrocar, lateral }: { areas: AreaBarra[]; ativa?: string; aoTrocar: (id: string) => void; lateral?: boolean }) {
  const ins = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const rol = useRef<ScrollView>(null);
  const larg0 = width < 700 ? Math.floor((width - spacing.xs * 2) / 5) : 86;
  const idx = areas.findIndex((a) => a.id === ativa);
  useEffect(() => { if (!lateral && areas.length > 4 && idx >= 0) rol.current?.scrollTo({ x: Math.max(0, (idx - 2) * larg0), animated: true }); }, [idx, lateral, areas.length, larg0]);  // a área ativa (ex.: passo do tour) fica à vista
  if (lateral) return (  // computador: menu da esquerda com ícone e nome, como o menu do app
    <ScrollView style={s.lado} contentContainerStyle={{ paddingVertical: spacing.lg, gap: 2 }} accessibilityRole="tablist" testID="barra-inferior">
      {areas.map((a) => {
        const on = a.id === ativa;
        return (
          <Pressable key={a.id} testID={a.testID} onPress={() => aoTrocar(a.id)} style={[s.itemLado, on && s.itemLadoOn, a.destaque && !on && s.destaqueLado]} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={a.rotulo}>
            <MaterialCommunityIcons name={a.icone as any} size={22} color={a.destaque && !on ? colors.onAccent : on ? colors.brandPrimary : colors.muted} />
            <Text style={[s.rotuloLado, on && s.on, a.destaque && !on && { color: colors.onAccent, fontWeight: "800" }]} numberOfLines={2}>{a.rotulo}</Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
  const larg = width < 700 ? Math.floor((width - spacing.xs * 2) / 5) : 86;  // celular: cabem 5 inteiros; o resto desliza
  return (
    <View style={[s.barra, { paddingBottom: Math.max(ins.bottom, spacing.xs) }]} accessibilityRole="tablist" testID="barra-inferior">
      <ScrollView ref={rol} horizontal={areas.length > 4} scrollEnabled={areas.length > 4} showsHorizontalScrollIndicator={false} snapToInterval={areas.length > 4 ? larg : undefined} decelerationRate="fast"
        contentContainerStyle={areas.length > 4 ? { paddingHorizontal: spacing.xs, flexGrow: 1, justifyContent: "center" } : { flex: 1 }} style={{ flex: 1 }}>
      {areas.map((a) => {
        const on = a.id === ativa;
        return (
          <Pressable key={a.id} testID={a.testID} onPress={() => aoTrocar(a.id)} style={[areas.length > 4 ? [s.itemRol, { width: larg }] : s.item, a.destaque && !on && s.destaqueRol]} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={a.rotulo}>
            <MaterialCommunityIcons name={a.icone as any} size={26} color={a.destaque && !on ? colors.onAccent : on ? colors.brandPrimary : colors.muted} />
            <Text style={[s.rotulo, areas.length > 4 && { fontSize: 12 }, on && s.on, a.destaque && !on && { color: colors.onAccent, fontWeight: "800" }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8}>{a.rotulo}</Text>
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
  destaqueLado: { backgroundColor: colors.accent, marginTop: spacing.sm },  // Adicionais em dourado: não confunde com a aba marcada (azul)
  destaqueRol: { backgroundColor: colors.accent, borderRadius: 12 },
  lado: { width: 210, flexGrow: 0, flexShrink: 0, backgroundColor: colors.surface, borderRightWidth: 1, borderRightColor: colors.border },
  itemLado: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 44, paddingHorizontal: spacing.md, marginHorizontal: spacing.xs, borderRadius: 24 },
  itemLadoOn: { backgroundColor: colors.brandTertiary },
  rotuloLado: { flex: 1, fontSize: 14, fontWeight: "600", color: colors.muted },
  traco: { width: 40, height: 3, borderRadius: 2, backgroundColor: colors.brandPrimary, marginTop: 2 },
});
