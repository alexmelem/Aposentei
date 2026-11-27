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
import { ProBubble } from "@/src/components/ProBubble";

/** Tela "Quero ajuda": só os planos pagos. */
export default function Plans() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { kind } = useLocalSearchParams<{ kind?: string }>();
  const maternity = kind === "maternidade";
  const [fixed, setFixed] = useState(false);
  const [closed, setClosed] = useState(false);
  useEffect(() => { api<any>("/plan-options").then((o) => { setFixed(o?.benefit === "auxilio_doenca"); setClosed(!!o?.closed); }).catch(() => {}); }, []);
  if (closed) return (
    <View style={styles.root}>
      <ScreenHeader title="Escolha sua ajuda" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="plans-closed">
        <Text style={styles.title}>A Aposentei! agora é só tecnologia</Text>
        <Text style={styles.body}>Não vendemos mais planos nem cobramos percentual dos atrasados. Você usa as ferramentas do app e, se quiser, contrata um advogado ou médico direto, pagando pelo app na conta dele.</Text>
        <ProBubble testID="plans-pro-bubble" />
        <PrimaryButton testID="plans-go-conference" title="Conferir meu CNIS/PPP com IA" variant="outline" onPress={() => router.push("/conferencia" as any)}
          icon={<MaterialCommunityIcons name="file-check" size={24} color={colors.brandPrimary} />} />
        <PrimaryButton testID="plans-go-guide" title="Guia grátis para pedir no Meu INSS" variant="outline" onPress={() => router.push("/govbr")} />
      </ScrollView>
    </View>
  );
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

      </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.muted },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
