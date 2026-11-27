import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Lembrete no caminho "Faça você mesmo": quem preferir ajuda profissional encontra advogados e médicos cadastrados no diretório. */
export function DiyHelpReminder({ testID = "diy-help-reminder" }: { testID?: string }) {
  const router = useRouter();
  return (
    <Pressable testID={testID} onPress={() => router.push("/profissionais" as any)} style={styles.box} accessibilityRole="button">
      <MaterialCommunityIcons name="hand-heart" size={32} color={colors.brandPrimary} />
      <View style={{ flex: 1 }}>
        <Text style={styles.title}>Prefere a ajuda de um profissional?</Text>
        <Text style={styles.text}>Veja advogados e médicos cadastrados e peça contato pelo mural.</Text>
        <Text style={styles.pay} testID={`${testID}-paylater`}>Você combina e paga direto ao profissional, pelo app. A plataforma não fica com percentual.</Text>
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
