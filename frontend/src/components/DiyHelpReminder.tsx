import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Lembrete no caminho "Faça você mesmo": se o cliente ainda não tem plano, oferece ajuda e leva aos planos pagos. */
export function DiyHelpReminder({ testID = "diy-help-reminder" }: { testID?: string }) {
  const router = useRouter();
  const [show, setShow] = useState(false);
  useEffect(() => { api<any>("/adhesion").then((a) => setShow(!a)).catch(() => {}); }, []);
  if (!show) return null;
  return (
    <Pressable testID={testID} onPress={() => router.push("/plans")} style={styles.box} accessibilityRole="button">
      <MaterialCommunityIcons name="hand-heart" size={32} color={colors.brandPrimary} />
      <View style={{ flex: 1 }}>
        <Text style={styles.title}>Está difícil fazer sozinho?</Text>
        <Text style={styles.text}>Nossa equipe pode fazer o pedido por você. Toque para conhecer os planos.</Text>
        <Text style={styles.pay} testID={`${testID}-paylater`}>Você só paga depois que o benefício for concedido e você estiver recebendo do INSS.</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.brandPrimary} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  box: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary, minHeight: 72 },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  pay: { fontSize: fontSize.base, color: colors.success, fontWeight: "800", lineHeight: 24, marginTop: 4 },
});
