import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, spacing } from "@/src/theme";

/** iPhone: no lugar das telas de compra. Sem link e sem convite para comprar fora (diretriz 3.1.1 da Apple). */
export function SemCompraIos({ titulo = "Planos e créditos" }: { titulo?: string }) {
  return (
    <View style={s.root} testID="sem-compra-ios">
      <ScreenHeader title={titulo} />
      <View style={s.box}>
        <MaterialCommunityIcons name="information-outline" size={48} color={colors.brandPrimary} />
        <Text style={s.t}>Esta opção não está disponível no aplicativo para iPhone.</Text>
        <Text style={s.p}>Os serviços que já estão na sua conta continuam liberados normalmente.</Text>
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
