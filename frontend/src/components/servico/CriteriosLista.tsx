import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type C = { id: string; criterio: string; resposta: string; favoravel: boolean | null; base_legal?: string };

/** Critérios fixos do pedido, todos respondidos depois da leitura, cada um marcado como favorável ou não ao segurado. */
export function CriteriosLista({ itens, testID }: { itens: C[]; testID: string }) {
  const [aberto, setAberto] = useState(false);
  if (!itens?.length) return null;
  const fav = itens.filter((c) => c.favoravel === true).length;
  const nv = itens.filter((c) => c.favoravel === null).length;
  return (
    <View style={{ gap: spacing.sm }} testID={testID}>
      <Pressable testID={`${testID}-abrir`} onPress={() => setAberto(!aberto)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <View style={{ flex: 1 }}>
          <Text style={s.t}>Critérios legais do pedido ({itens.length})</Text>
          <Text style={s.small}>{fav} favorável(is) · {itens.length - fav - nv} desfavorável(is){nv ? ` · ${nv} não verificado(s)` : ""}</Text>
        </View>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {aberto ? itens.map((c) => {
        const cor = c.favoravel === true ? colors.success : c.favoravel === false ? colors.error : colors.warning;
        return (
          <View key={c.id} style={[s.item, { borderLeftColor: cor }]} testID={`${testID}-${c.id}`}>
            <Text style={s.b}>{c.criterio}</Text>
            <Text style={s.p}>{c.resposta}</Text>
            <Text style={[s.tag, { color: cor }]}>{c.favoravel === true ? "Favorável" : c.favoravel === false ? "Desfavorável" : "Não verificado"}</Text>
            {c.base_legal ? <Text style={s.small}>Exigência legal: {c.base_legal}</Text> : null}
          </View>
        );
      }) : null}
    </View>
  );
}

const s = StyleSheet.create({
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  item: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, borderLeftWidth: 4 },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: 15, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  small: { fontSize: 14, color: colors.muted },
  tag: { fontSize: 13, fontWeight: "800" },
});
