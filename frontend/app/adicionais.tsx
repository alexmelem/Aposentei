import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { api } from "@/src/utils/api";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { UsoIaCard } from "@/src/components/office/UsoIaCard";
import { AdicionaisLista } from "@/src/components/office/AdicionaisLista";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { compraNoApp } from "@/src/utils/compras";

/** Adicionais: créditos (pacotes de usos) e serviços adicionais do plano, num só lugar. */
export default function Adicionais() {
  const router = useRouter();
  const pode = compraNoApp();
  const [temPlano, setTemPlano] = useState(true);
  useEffect(() => { api<any>("/office/uso").then((u) => setTemPlano(!!u?.plano)).catch(() => setTemPlano(false)); }, []);
  return (
    <View style={s.root}>
      <ScreenHeader title="Adicionais" />
      <ScrollView contentContainerStyle={s.scroll} testID="adicionais">
        <Text style={s.lead}>Compre créditos para mais usos com IA e contrate serviços adicionais do seu plano.</Text>
        <Text style={s.h2}>Créditos</Text>
        <UsoIaCard />
        {temPlano ? null : <Text style={s.d}>Os pacotes de créditos aparecem aqui quando o escritório tem um plano ativo.{pode ? " Escolha um plano abaixo para começar." : ""}</Text>}
        <Text style={s.h2}>Serviços adicionais (compra separada)</Text>
        {pode ? (
          <>
            <AdicionaisLista />
            <Item testID="adicionais-planos" icone="cart-plus" t="Planos" d="Básico, Intermediário e Pró: compare e troque de plano." onPress={() => router.push("/planos" as any)} />
            <Item testID="adicionais-funcoes" icone="view-grid-plus-outline" t="Minhas funções" d="Veja o que já está contratado e o que pode adicionar." onPress={() => router.push("/minhas-funcoes" as any)} />
          </>
        ) : <Text style={s.lead} testID="adicionais-fora">A contratação de serviços adicionais é feita pelo site do Aposentei!.</Text>}
      </ScrollView>
    </View>
  );
}

function Item({ icone, t, d, onPress, testID }: { icone: string; t: string; d: string; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={({ pressed }) => [s.item, pressed && { opacity: 0.85 }]} accessibilityRole="button">
      <MaterialCommunityIcons name={icone as any} size={28} color={colors.brandPrimary} />
      <View style={{ flex: 1 }}><Text style={s.t}>{t}</Text><Text style={s.d}>{d}</Text></View>
      <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
    </Pressable>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
});
