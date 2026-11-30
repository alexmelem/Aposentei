import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PlanQuestions } from "./PlanQuestions";
import { api } from "@/src/utils/api";
import { ProBubble } from "./ProBubble";

/** Depois da análise: guia grátis, diretório de profissionais cadastrados e conferência por IA. */
export function PlanChooser({ title = "Como você quer seguir?" }: { title?: string }) {
  const router = useRouter();
  const go = (path: string, to: any) => { api("/path-choice", { method: "POST", body: JSON.stringify({ path }) }).catch(() => {}); router.push(to); };
  return (
    <View style={styles.wrap} testID="plan-chooser">
      <Text style={styles.h}>{title}</Text>
      <Pressable testID="plan-choose-self" onPress={() => go("sozinho", "/govbr")} accessibilityRole="button"
        style={({ pressed }) => [styles.bubble, pressed && { opacity: 0.85 }]}>
        <View style={styles.icon}><MaterialCommunityIcons name="map-marker-path" size={30} color={colors.brandPrimary} /></View>
        <View style={styles.body}>
          <Text style={styles.bTitle}>Faça você mesmo — guia grátis</Text>
          <Text style={styles.text}>Para quem já tem experiência: passo a passo para pedir direto no Meu INSS.</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={30} color={colors.muted} />
      </Pressable>
      <>
        <ProBubble testID="chooser-pro-bubble" />
        <Pressable testID="chooser-conference" onPress={() => router.push("/conferencia" as any)} accessibilityRole="button" style={({ pressed }) => [styles.bubble, pressed && { opacity: 0.85 }]}>
          <View style={styles.icon}><MaterialCommunityIcons name="file-check" size={30} color={colors.brandPrimary} /></View>
          <View style={styles.body}>
            <Text style={styles.bTitle}>Conferência do CNIS/PPP por IA</Text>
            <Text style={styles.text}>Item por item, com o que cada pendência pode causar e como corrigir.</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={30} color={colors.muted} />
        </Pressable>
      </>
      <PlanQuestions testID="chooser-questions" />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.md },
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88, borderRadius: 20, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  bubbleHot: { backgroundColor: colors.accent, borderColor: colors.accent, borderWidth: 1 },
  bTitle: { fontSize: fontSize.base, fontWeight: "900", color: colors.onSurface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, overflow: "hidden" },
  cardStrong: { borderColor: colors.brandPrimary },
  cardOpen: { borderColor: colors.brandPrimary, borderWidth: 2 },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 88 },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  body: { flex: 1, gap: 2 },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  price: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  text: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  fine: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, fontWeight: "700" },
  tag: { alignSelf: "flex-start", fontSize: 13, fontWeight: "800", color: colors.success, backgroundColor: colors.surfaceSecondary, paddingHorizontal: 8, paddingVertical: 2, borderRadius: radius.sm, overflow: "hidden" },
  form: { gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  checkRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 56 },
  box: { width: 40, height: 40, borderRadius: 8, borderWidth: 3, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  checkText: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  cmp: { gap: spacing.sm },
  cmpCard: { gap: 6, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cmpHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginBottom: 4 },
  cmpRow: { flexDirection: "row", alignItems: "flex-start", gap: spacing.xs },
  cmpT: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 21 },
  cmpCta: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, marginTop: 4 },
  more: { minHeight: 44, justifyContent: "center" },
  steps: { gap: 6, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  stepsH: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  stepRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  stepNum: { width: 30, height: 30, borderRadius: 15, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  stepNumT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  stepT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
});
