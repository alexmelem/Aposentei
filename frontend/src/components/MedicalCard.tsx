import { StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Benefícios em que o laudo médico é a prova principal. */
export const MEDICAL_BENEFITS = ["auxilio_doenca", "auxilio_acidente", "aposentadoria_invalidez", "bpc", "aposentadoria_pcd"];

/** Cartão "Consulta médica pelo app": leva para a área médica (enviar laudo ou agendar consulta com médico cadastrado). */
export function MedicalCard({ testID = "medical-card" }: { testID?: string }) {
  const router = useRouter();
  return (
    <View style={styles.card} testID={testID}>
      <View style={styles.row}>
        <MaterialCommunityIcons name="stethoscope" size={36} color={colors.brandPrimary} />
        <Text style={styles.h}>Precisa de laudo médico?</Text>
      </View>
      <Text style={styles.t}>Para este benefício, o INSS pede laudo médico com CID. Envie o seu laudo ou agende pelo app uma consulta com um médico cadastrado. O app apenas agenda a consulta e não se responsabiliza por ela.</Text>
      <PrimaryButton testID={`${testID}-go`} title="Agendar consulta médica" onPress={() => router.push("/(tabs)/medico")}
        icon={<MaterialCommunityIcons name="calendar-plus" size={26} color={colors.onBrandPrimary} />} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
