import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Aviso de que o app é privado e não tem vínculo com o governo/INSS (política de Representação enganosa da Google Play). */
export function OfficialNotice({ testID = "official-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID} accessibilityRole="text">
      <MaterialCommunityIcons name="information" size={24} color={colors.muted} />
      <Text style={styles.t}>
        O INSS Fácil é um serviço privado de apoio. <Text style={styles.b}>Não somos órgão do governo</Text> e não temos vínculo com o INSS. Você também pode pedir de graça pelo Meu INSS (gov.br) ou pelo telefone 135.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  t: { flex: 1, fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  b: { fontWeight: "800", color: colors.onSurface },
});
