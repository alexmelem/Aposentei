import { Linking, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export const INSS_URL = "https://www.gov.br/inss/pt-br";
export const MEU_INSS_URL = "https://meu.inss.gov.br";

/** Links oficiais do governo para o cliente consultar, se quiser. */
export function OfficialLinks({ testID = "official-links" }: { testID?: string }) {
  return (
    <Text style={styles.t} testID={testID}>
      Para informações oficiais, acesse o site do INSS:{" "}
      <Text style={styles.link} onPress={() => Linking.openURL(INSS_URL)} accessibilityRole="link" testID={`${testID}-inss`}>gov.br/inss</Text>
      {" "}ou o{" "}
      <Text style={styles.link} onPress={() => Linking.openURL(MEU_INSS_URL)} accessibilityRole="link" testID={`${testID}-meuinss`}>Meu INSS</Text>.
    </Text>
  );
}

/** Aviso de que o app é privado e não tem vínculo com o governo/INSS (política de Representação enganosa da Google Play). */
export function OfficialNotice({ testID = "official-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID} accessibilityRole="text">
      <MaterialCommunityIcons name="information" size={24} color={colors.muted} />
      <View style={{ flex: 1, gap: 4 }}>
        <Text style={styles.t}>
          O Aposentei! é um app privado de apoio administrativo e acessibilidade. <Text style={styles.b}>Não somos órgão do governo</Text> e não temos vínculo com o INSS.
        </Text>
        <OfficialLinks testID={`${testID}-links`} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  t: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  b: { fontWeight: "800", color: colors.onSurface },
  link: { color: colors.brandPrimary, fontWeight: "800", textDecorationLine: "underline" },
});
