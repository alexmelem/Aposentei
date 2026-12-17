import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL } from "@/src/utils/api";

export const PRIVACY_URL = `${API_URL}/api/privacidade`;
export const openPrivacy = () => Linking.openURL(PRIVACY_URL);
export const TERMS_URL = `${API_URL}/api/termos`;
export const DISCLAIMER_URL = `${API_URL}/api/isencao`;
const openTerms = () => Linking.openURL(TERMS_URL);

/** Aviso de que documentos e respostas são analisados por IA de outras empresas (exigência Play Store / LGPD). */
export function AiNotice({ testID = "ai-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID}>
      <MaterialCommunityIcons name="robot-outline" size={18} color={colors.muted} />
      <View style={{ flex: 1 }}>
        <Text style={styles.text}>
          Seus documentos e respostas são analisados por inteligência artificial de outras empresas (Anthropic, Google e OpenAI), só para o seu pedido.
        </Text>
        <Pressable onPress={openPrivacy} accessibilityRole="link" testID={`${testID}-saiba-mais`} style={{ minHeight: 44, justifyContent: "center", alignSelf: "flex-start" }}>
          <Text style={[styles.link, { paddingVertical: 0 }]}>Saiba mais</Text>
        </Pressable>
      </View>
    </View>
  );
}

/** Links para os Termos de Uso e a Política de Privacidade. */
export function PrivacyLink({ testID = "privacy-link", prefix = "" }: { testID?: string; prefix?: string }) {
  return (
    <View style={styles.plink}>
      <Text style={styles.ptext}>
        {prefix}
        <Text testID={`${testID}-terms`} style={styles.link} onPress={openTerms} accessibilityRole="link">Termos de Uso</Text>
        {" e "}
        <Text testID={testID} style={styles.link} onPress={openPrivacy} accessibilityRole="link">Política de Privacidade</Text>
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.xs, alignItems: "flex-start", paddingVertical: spacing.xs, borderRadius: radius.md },
  text: { flex: 1, fontSize: 16, color: colors.muted, lineHeight: 19 },
  link: { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline", paddingVertical: 12, paddingHorizontal: 4 },
  plink: { minHeight: 44, justifyContent: "center", alignItems: "center", paddingHorizontal: spacing.sm },
  ptext: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
});
