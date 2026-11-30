import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, spacing } from "@/src/theme";
import { ProBubble } from "@/src/components/ProBubble";

/** "Escolha sua ajuda": ferramentas do app + contratação direta de médicos e advogados cadastrados. */
export default function Plans() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  return (
    <View style={styles.root}>
      <ScreenHeader title="Escolha sua ajuda" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="plans-closed">
        <Text style={styles.title}>Você escolhe como seguir</Text>
        <Text style={styles.body}>O Aposentei! é uma plataforma de tecnologia: você usa as ferramentas do app e, se quiser, contrata um advogado ou médico cadastrado. A contratação é direta entre você e o profissional, com pagamento pelo app.</Text>
        <ProBubble testID="plans-pro-bubble" />
        <PrimaryButton testID="plans-go-conference" title="Conferir meu CNIS/PPP com IA" variant="outline" onPress={() => router.push("/conferencia" as any)}
          icon={<MaterialCommunityIcons name="file-check" size={24} color={colors.brandPrimary} />} />
        <PrimaryButton testID="plans-go-protocolo" title="Pedido automatizado no Meu INSS" variant="outline" onPress={() => router.push("/protocolo" as any)}
          icon={<MaterialCommunityIcons name="robot" size={24} color={colors.brandPrimary} />} />
        <PrimaryButton testID="plans-go-guide" title="Guia grátis para pedir no Meu INSS" variant="outline" onPress={() => router.push("/govbr")} />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
