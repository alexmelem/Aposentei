import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { StoryVideo, Scene } from "@/src/components/StoryVideo";
import { HelpButton } from "@/src/components/HelpButton";
import { colors, fontSize, spacing } from "@/src/theme";
import { useConfig } from "@/src/utils/config";
import { PlanChooser } from "@/src/components/PlanChooser";

const SCENES: Scene[] = [
  { icon: "account-check", title: "1. Você se cadastra", text: "Responde as perguntas e já sabe qual benefício pedir." },
  { icon: "file-upload", title: "2. Envia os documentos", text: "Tira fotos dos documentos aqui no app. A gente confere tudo." },
  { icon: "draw-pen", title: "3. Assina a procuração", text: "Assina pelo celular, com uma selfie. Sem sair de casa." },
  { icon: "send-check", title: "4. Pedido no INSS", text: "O pedido é feito no Meu INSS e acompanhado toda semana." },
  { icon: "bell-ring", title: "5. Você é avisado", text: "Cada novidade chega no app. Só paga se o benefício for aprovado." },
];
export default function HowItWorks() {
  const insets = useSafeAreaInsets();
  const cfg = useConfig();

  return (
    <View style={styles.root}>
      <ScreenHeader title="Como funciona" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <Text style={styles.h}>Veja como seu pedido anda</Text>
        <StoryVideo scenes={SCENES} url={cfg?.process_video_url || undefined} />
        <PlanChooser title="Escolha como seguir" />
        <HelpButton step="Escolha do plano" compact testID="hiw-help" />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
});
