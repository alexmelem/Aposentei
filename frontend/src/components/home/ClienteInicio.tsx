import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { MarcaEscritorio } from "@/src/components/office/MarcaEscritorio";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Acesso simples do cliente de um escritório: enviar documentos e ver o andamento do caso, sem comprar serviços. */
export function ClienteInicio() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { user } = useAuth() as any;
  const [lista, setLista] = useState<any[] | null>(null);
  useFocusEffect(useCallback(() => { api<any[]>("/app/casos/meu/transferencias").then(setLista).catch(() => setLista([])); }, []));
  const vinc = (lista || []).filter((t) => t.status === "vinculada");
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg }]} testID="cliente-inicio">
      <Logo size={44} horizontal />
      <Text style={s.h1}>{user?.name ? `Olá, ${user.name.split(" ")[0]}.` : "Olá."}</Text>
      <Text style={s.lead}>Aqui você envia os documentos e acompanha o caso que o escritório cuida para você.</Text>
      <Text style={s.h2}>Meu caso</Text>
      {lista === null ? <ActivityIndicator color={colors.brandPrimary} /> : !vinc.length ? (
        <View style={s.card} testID="cliente-sem-escritorio">
          <Text style={s.t}>Ainda não há escritório ligado ao seu caso</Text>
          <Text style={s.d}>Gere um código e passe ao escritório que cuida do seu caso. Você escolhe o que ele pode ver.</Text>
          <Pressable testID="cliente-compartilhar" onPress={() => router.push("/levar-advogado" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Ligar meu caso ao escritório</Text></Pressable>
        </View>
      ) : vinc.map((t) => (
        <View key={t.transf_id} style={s.card} testID={`cliente-caso-${t.transf_id}`}>
          <MarcaEscritorio marca={t.marca} legenda="Escritório que cuida do seu caso" testID={`cliente-marca-${t.transf_id}`} />
          <Text style={s.t}>{t.escritorio || "Escritório"}</Text>
          {(t.devolutivas || []).length ? (t.devolutivas || []).map((d: any) => (
            <View key={d.id} style={s.dev}><Text style={s.t}>{d.titulo}</Text><Text style={s.d}>{d.texto}</Text></View>
          )) : <Text style={s.d}>O escritório ainda não enviou novidades.</Text>}
        </View>
      ))}
      <Pressable testID="cliente-docs" onPress={() => router.push("/(tabs)/documentos" as any)} style={s.item} accessibilityRole="button">
        <MaterialCommunityIcons name="folder-upload-outline" size={28} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}><Text style={s.t}>Enviar documentos</Text><Text style={s.d}>Envie as fotos ou os PDFs que o escritório pediu.</Text></View>
        <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
      </Pressable>
      {vinc.length ? <Pressable testID="cliente-compartilhamentos" onPress={() => router.push("/levar-advogado" as any)} style={s.item} accessibilityRole="button">
        <MaterialCommunityIcons name="share-variant-outline" size={28} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}><Text style={s.t}>O que o escritório pode ver</Text><Text style={s.d}>Veja ou cancele o compartilhamento.</Text></View>
        <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
      </Pressable> : null}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 720, alignSelf: "center", paddingBottom: spacing.xxl },
  h1: { fontSize: 30, lineHeight: 38, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  dev: { padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface, gap: 2 },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
