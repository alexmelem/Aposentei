import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PaidPlans } from "@/src/components/PlanChooser";
import { StoryVideo, PAYMENT_SCENES } from "@/src/components/StoryVideo";
import { colors, fontSize, spacing } from "@/src/theme";

/** Tela "Quero ajuda": só os planos pagos. */
export default function Plans() {
  const insets = useSafeAreaInsets();
  return (
    <View style={styles.root}>
      <ScreenHeader title="Escolha sua ajuda" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <StoryVideo scenes={PAYMENT_SCENES} testID="pay-video" variant="yellow" />
        <Text style={styles.lead}>Toque no plano para ver e confirmar.</Text>
        <PaidPlans />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.muted },
});
