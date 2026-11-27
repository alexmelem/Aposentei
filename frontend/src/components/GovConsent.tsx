import { Pressable, StyleSheet, Text } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";

export const GOV_CONSENT_TEXT =
  "Autorizo o suporte técnico de extração do meu CNIS. Sei que a minha senha gov.br fica só na memória do sistema, criptografada, por no máximo 2 dias úteis, e é destruída assim que a equipe anexar o CNIS no app (ou quando o prazo vencer). Ela não é gravada em banco de dados, backups ou registros, nem passada a terceiros. Comprometo-me a trocar a minha senha gov.br logo depois.";

/** Balão de marcar obrigatório antes de guardar o login do Meu INSS (LGPD). */
export function GovConsent({ value, onChange, testID }: { value: boolean; onChange: (v: boolean) => void; testID?: string }) {
  return (
    <Pressable testID={testID} onPress={() => onChange(!value)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: value }}>
      <MaterialCommunityIcons name={value ? "checkbox-marked" : "checkbox-blank-outline"} size={36} color={colors.brandPrimary} />
      <Text style={styles.text}>{GOV_CONSENT_TEXT}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 64 },
  text: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
