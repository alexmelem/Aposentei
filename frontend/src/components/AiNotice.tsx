import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL } from "@/src/utils/api";

export const PRIVACY_URL = `${API_URL}/api/privacidade`;
export const openPrivacy = () => Linking.openURL(PRIVACY_URL);

/** Aviso de que documentos e respostas são analisados por IA de outras empresas (exigência Play Store / LGPD). */
export function AiNotice({ testID = "ai-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID}>
      <MaterialCommunityIcons name="robot-outline" size={22} color={colors.muted} />
      <Text style={styles.text}>
        Seus documentos e respostas são analisados por inteligência artificial de outras empresas (Anthropic, Google e OpenAI), só para o seu pedido.{" "}
        <Text style={styles.link} onPress={openPrivacy} accessibilityRole="link">Saiba mais</Text>
      </Text>
    </View>
  );
}

/** Link para a Política de Privacidade. */
export function PrivacyLink({ testID = "privacy-link", prefix = "" }: { testID?: string; prefix?: string }) {
  return (
    <Pressable testID={testID} onPress={openPrivacy} style={styles.plink} accessibilityRole="link">
      <Text style={styles.ptext}>{prefix}<Text style={styles.link}>Política de Privacidade</Text></Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  text: { flex: 1, fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  link: { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" },
  plink: { minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.sm },
  ptext: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
});
