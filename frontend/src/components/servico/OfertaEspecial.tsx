import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`;

/** Oferta especial depois de concluir um serviço: os correlacionados com 10% de desconto, por tempo limitado. */
export function OfertaEspecial({ origem, testID }: { origem?: string; testID: string }) {
  const router = useRouter();
  const [of, setOf] = useState<{ pct: number; itens: any[] } | null>(null);
  useFocusEffect(useCallback(() => { api<any>("/ofertas").then(setOf).catch(() => {}); }, []));
  const itens = (of?.itens || []).filter((i) => !origem || i.origem === origem);
  if (!itens.length) return null;
  return (
    <View style={s.box} testID={testID}>
      <View style={s.row}><MaterialCommunityIcons name="tag-heart" size={24} color={colors.brandPrimary} /><Text style={s.h}>Oferta especial: {of!.pct}% de desconto</Text></View>
      <Text style={s.small}>Você concluiu um serviço. Estes completam o seu resultado e saem com desconto por 15 dias.</Text>
      {itens.map((i) => (
        <Pressable key={i.slug} testID={`${testID}-${i.slug}`} onPress={() => router.push({ pathname: "/servico/[slug]", params: { slug: i.slug } } as any)} style={s.item} accessibilityRole="button">
          <View style={{ flex: 1 }}>
            <Text style={s.nome}>{i.nome}</Text>
            <Text style={s.small}><Text style={s.riscado}>{brl(i.preco_centavos)}</Text>  <Text style={s.preco}>{brl(i.preco_oferta_centavos)}</Text></Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
        </Pressable>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, flex: 1 },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  item: { flexDirection: "row", alignItems: "center", minHeight: 64, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  nome: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  riscado: { textDecorationLine: "line-through", color: colors.muted },
  preco: { fontWeight: "800", color: colors.success },
});
