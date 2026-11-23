import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { useEffect, useState } from "react";
import { api } from "@/src/utils/api";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PaidPlans } from "@/src/components/PlanChooser";
import { PlanCompare } from "@/src/components/PlanCompare";
import { StoryVideo, PAYMENT_SCENES } from "@/src/components/StoryVideo";
import { InstallmentSimulator } from "@/src/components/InstallmentSimulator";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { colors, fontSize, spacing } from "@/src/theme";

/** Tela "Quero ajuda": só os planos pagos. */
export default function Plans() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { kind } = useLocalSearchParams<{ kind?: string }>();
  const maternity = kind === "maternidade";
  const [fixed, setFixed] = useState(false);
  useEffect(() => { api<any>("/plan-options").then((o) => setFixed(o?.benefit === "auxilio_doenca")).catch(() => {}); }, []);
  return (
    <View style={styles.root}>
      <ScreenHeader title="Escolha sua ajuda" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
        <StoryVideo scenes={PAYMENT_SCENES} testID="pay-video" variant="yellow" />
        <Text style={styles.lead}>Toque no plano para ver e confirmar.</Text>
        <PaidPlans maternity={maternity} />
        {!maternity ? <PlanCompare /> : null}
        {!maternity && !fixed ? <InstallmentSimulator /> : null}
        <PrimaryButton testID="plans-doubts" title="Tirar dúvidas sobre a contratação" variant="outline" onPress={() => router.push({ pathname: "/help", params: { purpose: "duvidas" } })}
          icon={<MaterialCommunityIcons name="account-question" size={26} color={colors.brandPrimary} />} />
        <Text style={styles.lead}>Converse por vídeo com a nossa equipe, sem compromisso.</Text>
      </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.muted },
});
