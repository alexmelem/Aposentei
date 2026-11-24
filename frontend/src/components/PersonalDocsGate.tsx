import { StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PrimaryButton } from "./PrimaryButton";

/** Bloqueio: contrato, declarações e formulários só depois de enviar RG ou CNH, CPF e comprovante de endereço. */
export function PersonalDocsGate({ missing }: { missing: string[] }) {
  const router = useRouter();
  return (
    <View style={styles.box} testID="personal-docs-gate">
      <MaterialCommunityIcons name="card-account-details-outline" size={40} color={colors.brandPrimary} />
      <Text style={styles.h}>Primeiro, envie seus documentos</Text>
      <Text style={styles.t}>Para preparar os documentos do seu pedido, precisamos de:</Text>
      {missing.map((m) => (
        <View key={m} style={styles.row}>
          <MaterialCommunityIcons name="circle-outline" size={20} color={colors.muted} />
          <Text style={styles.t}>{m}</Text>
        </View>
      ))}
      <PrimaryButton testID="personal-docs-send" title="Enviar documentos" onPress={() => router.push("/documents")} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
});
