import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export const PREVIEW_TEXT = "Esta é uma análise prévia, sujeita a modificações a depender da documentação apresentada. Quem decide é o INSS (ou a Justiça).";
export const DOCS_DECLARATION = "Sei que a obrigação de apresentar a documentação é minha e declaro que todas as informações e documentos que apresento são verdadeiros e fiéis à realidade, responsabilizando-me por eles.";

/** Aviso de que o resultado mostrado é uma análise prévia e pode mudar conforme os documentos. */
export function PreviewNotice({ testID = "preview-notice" }: { testID?: string }) {
  return (
    <View style={styles.box} testID={testID} accessibilityRole="text">
      <MaterialCommunityIcons name="alert-circle-outline" size={24} color={colors.onBrandTertiary} />
      <Text style={styles.t}><Text style={styles.b}>Análise prévia.</Text> Pode mudar a depender da documentação apresentada. Quem decide é o INSS (ou a Justiça).</Text>
    </View>
  );
}

/** Aviso de que a documentação é obrigação do usuário e de que ele responde pela veracidade. */
export function DocsResponsibility({ testID = "docs-responsibility" }: { testID?: string }) {
  return (
    <View style={[styles.box, styles.neutral]} testID={testID} accessibilityRole="text">
      <MaterialCommunityIcons name="file-document-check-outline" size={24} color={colors.muted} />
      <Text style={[styles.t, { color: colors.muted }]}>
        <Text style={[styles.b, { color: colors.onSurface }]}>Os documentos são sua responsabilidade.</Text> Cabe a você apresentar a documentação. Ao enviar, você reconhece que as informações e os documentos são verdadeiros e fiéis à realidade e se responsabiliza por eles.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  neutral: { backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  t: { flex: 1, fontSize: fontSize.sm, color: colors.onBrandTertiary, lineHeight: 22 },
  b: { fontWeight: "800" },
});
