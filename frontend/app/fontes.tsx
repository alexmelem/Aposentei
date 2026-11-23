import { Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { router } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { OFFICIAL_SOURCES } from "@/src/components/OfficialNotice";
import { DISCLAIMER_URL } from "@/src/components/AiNotice";

/** Aviso legal (app não oficial) + lista das fontes oficiais do governo usadas nas informações do app. */
export default function Fontes() {
  const insets = useSafeAreaInsets();
  return (
    <ScrollView style={styles.root} contentContainerStyle={{ padding: spacing.md, paddingTop: insets.top + spacing.md, paddingBottom: insets.bottom + spacing.xxl, gap: spacing.md }} testID="fontes-screen">
      <Pressable onPress={() => (router.canGoBack() ? router.back() : router.replace("/(tabs)"))} style={styles.back} accessibilityRole="button" testID="fontes-back">
        <MaterialCommunityIcons name="arrow-left" size={24} color={colors.onSurface} />
        <Text style={styles.backT}>Voltar</Text>
      </Pressable>
      <Text style={styles.h1}>Aviso legal e fontes oficiais</Text>

      <View style={styles.warn} testID="fontes-disclaimer">
        <MaterialCommunityIcons name="alert-circle" size={28} color={colors.onSurface} />
        <View style={{ flex: 1, gap: spacing.xs }}>
          <Text style={styles.warnH}>O Aposentei! NÃO é um app do governo</Text>
          <Text style={styles.t}>
            O Aposentei! é um serviço <Text style={styles.b}>privado</Text>. Não representa, não é mantido e não tem vínculo com o INSS, o Ministério da Previdência Social, o gov.br ou qualquer outro órgão público.
            Os pedidos de benefício são decididos somente pelo INSS (ou pela Justiça). Você também pode fazer o seu pedido de graça, diretamente nos canais oficiais abaixo ou pelo telefone 135.
          </Text>
        </View>
      </View>

      <Pressable onPress={() => Linking.openURL(DISCLAIMER_URL)} style={styles.termBtn} accessibilityRole="link" testID="fontes-disclaimer-term">
        <MaterialCommunityIcons name="file-document-outline" size={24} color={colors.onBrandPrimary} />
        <Text style={styles.termT}>Ler o Termo de Isenção de Vínculo com o Governo</Text>
      </Pressable>

      <Text style={styles.h2}>De onde vêm as informações do app</Text>
      <Text style={styles.t}>As regras de benefícios, documentos e prazos mostradas no app são baseadas nestas fontes oficiais. Toque para abrir:</Text>
      {OFFICIAL_SOURCES.map((s, i) => (
        <Pressable key={s.url} onPress={() => Linking.openURL(s.url)} style={styles.src} accessibilityRole="link" testID={`fonte-${i}`}>
          <MaterialCommunityIcons name="bank" size={24} color={colors.brandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={styles.srcT}>{s.name}</Text>
            <Text style={styles.url}>{s.url}</Text>
          </View>
          <MaterialCommunityIcons name="open-in-new" size={20} color={colors.muted} />
        </Pressable>
      ))}
      <Text style={styles.note}>Telefone oficial do INSS: 135 (ligação gratuita de telefone fixo).</Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  back: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44, alignSelf: "flex-start" },
  backT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  h1: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.warningContainer ?? colors.surfaceSecondary, borderWidth: 2, borderColor: colors.warning },
  warnH: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  b: { fontWeight: "800" },
  src: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 56, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  srcT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  url: { fontSize: fontSize.sm, color: colors.brandPrimary, textDecorationLine: "underline" },
  note: { fontSize: fontSize.sm, color: colors.muted },
  termBtn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm, minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  termT: { flexShrink: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
});
