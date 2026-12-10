import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PagarNoSite } from "@/src/components/PagarNoSite";
import { colors, fontSize, spacing } from "@/src/theme";

/** iPhone: no lugar das telas de compra que a App Store não vende; avisa e oferece o pagamento pelo site. */
export function SemCompraIos({ titulo = "Planos e créditos", rota = "planos" }: { titulo?: string; rota?: string }) {
  return (
    <View style={s.root} testID="sem-compra-ios">
      <ScreenHeader title={titulo} />
      <View style={s.box}>
        <MaterialCommunityIcons name="information-outline" size={48} color={colors.brandPrimary} />
        <Text style={s.t}>Esta opção não está disponível pela App Store.</Text>
        <Text style={s.p}>Os serviços que já estão na sua conta continuam liberados normalmente.</Text>
        <PagarNoSite rota={rota} />
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  box: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.md, padding: spacing.lg },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center", lineHeight: 30 },
  p: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", lineHeight: 26 },
});
