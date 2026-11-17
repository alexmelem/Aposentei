import { StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, spacing } from "@/src/theme";

/** Página não encontrada, em português. */
export default function NotFound() {
  const router = useRouter();
  return (
    <View style={styles.root} testID="not-found">
      <MaterialCommunityIcons name="map-marker-question" size={72} color={colors.brandPrimary} />
      <Text style={styles.h}>Página não encontrada</Text>
      <Text style={styles.t}>Este endereço não existe no app. Toque abaixo para voltar ao início.</Text>
      <PrimaryButton testID="not-found-home" title="Voltar ao início" onPress={() => router.replace("/")} />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.md, padding: spacing.lg, backgroundColor: colors.surface },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  t: { fontSize: fontSize.base, color: colors.muted, textAlign: "center" },
});
