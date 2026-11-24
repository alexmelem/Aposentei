import { Linking, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";
import { PrimaryButton } from "./PrimaryButton";

import { API_URL } from "@/src/utils/api";

/** Dúvidas sobre os planos: reunião com a equipe ou WhatsApp (sem exibir o número). */
export function PlanQuestions({ testID = "plan-questions" }: { testID?: string }) {
  const router = useRouter();
  // O número do time comercial fica só no servidor: o botão abre um link que redireciona ao WhatsApp.
  const wa = () => Linking.openURL(`${API_URL}/api/contato/whatsapp`);
  return (
    <View style={styles.wrap} testID={testID}>
      <Text style={styles.h}>Ficou com dúvida sobre os planos?</Text>
      <PrimaryButton testID={`${testID}-meet`} title="Agendar conversa com a equipe" variant="outline" onPress={() => router.push({ pathname: "/help", params: { purpose: "duvidas" } })}
        icon={<MaterialCommunityIcons name="calendar-account" size={24} color={colors.brandPrimary} />} />
      <PrimaryButton testID={`${testID}-wa`} title="Falar no WhatsApp" variant="outline" onPress={wa}
        icon={<MaterialCommunityIcons name="whatsapp" size={24} color={colors.brandPrimary} />} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, paddingTop: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "700", color: colors.muted, textAlign: "center" },
});
