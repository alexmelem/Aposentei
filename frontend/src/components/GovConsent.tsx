import { Pressable, StyleSheet, Text } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";

export const GOV_CONSENT_TEXT =
  "Concordo com a disponibilização e a guarda dos meus dados de acesso ao Meu INSS (gov.br), que serão usados estritamente para os serviços oferecidos no App Aposentei!, sendo vedada a disponibilização a terceiros. Sei que posso excluir essas informações a qualquer momento.";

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
