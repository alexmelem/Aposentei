import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { router } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** iPhone (modo Apple ou sem pagamentos) e Android: no lugar das telas de compra digital por fora da loja. */
export function SemCompraIos({ titulo = "Planos e créditos" }: { titulo?: string; rota?: string }) {
  const android = Platform.OS === "android";
  return (
    <View style={s.root} testID="sem-compra-ios">
      <ScreenHeader title={titulo} />
      <View style={s.box}>
        <MaterialCommunityIcons name="information-outline" size={48} color={colors.brandPrimary} />
        <Text style={s.t}>{android ? "No Android, planos e créditos são assinados pelo Google Play." : "Esta opção não é vendida pela App Store."}</Text>
        <Text style={s.p}>Os serviços que já estão na sua conta continuam liberados normalmente.</Text>
        {android ? (
          <Pressable testID="sem-compra-google-play" onPress={() => router.push("/assinar-loja" as any)} style={s.cta} accessibilityRole="button">
            <Text style={s.ctaT}>Assinar pelo Google Play</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  box: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.md, padding: spacing.lg },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center", lineHeight: 30 },
  p: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", lineHeight: 26 },
  cta: { minHeight: 52, paddingHorizontal: spacing.xl, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
});
