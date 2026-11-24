import { useEffect, useState } from "react";
import { Linking, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";
import { PrimaryButton } from "./PrimaryButton";
import { api } from "@/src/utils/api";

/** Dúvidas sobre os planos: reunião com a equipe, e WhatsApp só depois da análise (o número fica no servidor). */
export function PlanQuestions({ testID = "plan-questions" }: { testID?: string }) {
  const router = useRouter();
  const [waUrl, setWaUrl] = useState<string | null>(null);
  useEffect(() => {
    api<{ url: string }>("/contato/whatsapp").then((r) => setWaUrl(r.url)).catch(() => setWaUrl(null));
  }, []);
  return (
    <View style={styles.wrap} testID={testID}>
      <Text style={styles.h}>Ficou com dúvida sobre os planos?</Text>
      <PrimaryButton testID={`${testID}-meet`} title="Agendar conversa com a equipe" variant="outline" onPress={() => router.push({ pathname: "/help", params: { purpose: "duvidas" } })}
        icon={<MaterialCommunityIcons name="calendar-account" size={24} color={colors.brandPrimary} />} />
      {waUrl ? (
        <PrimaryButton testID={`${testID}-wa`} title="Falar no WhatsApp" variant="outline" onPress={() => Linking.openURL(waUrl)}
          icon={<MaterialCommunityIcons name="whatsapp" size={24} color={colors.brandPrimary} />} />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, paddingTop: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "700", color: colors.muted, textAlign: "center" },
});
