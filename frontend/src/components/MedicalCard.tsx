import { StyleSheet, Text, View } from "react-native";

import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";

import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Benefícios em que o laudo médico é a prova principal. */
export const MEDICAL_BENEFITS = ["auxilio_doenca", "auxilio_acidente", "aposentadoria_invalidez", "bpc", "aposentadoria_pcd"];

/** Cartão "Consulta médica pelo app": leva para a área médica (enviar laudo ou agendar consulta com médico cadastrado). */
export function MedicalCard({ testID = "medical-card" }: { testID?: string }) {
  return (
    <View style={styles.card} testID={testID}>
      <View style={styles.row}>
        <MaterialCommunityIcons name="stethoscope" size={36} color={colors.brandPrimary} />
        <Text style={styles.h}>Precisa de laudo médico?</Text>
      </View>
      <Text style={styles.t}>Para este benefício, o INSS pede laudo médico com CID. Peça o laudo ao médico que acompanha você e envie pelo app em Documentos.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
