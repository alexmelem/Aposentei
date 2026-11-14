import { useEffect, useRef, useState } from "react";
import { Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { WebView } from "react-native-webview";
import Animated, { FadeIn, FadeOut } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useConfig } from "@/src/utils/config";

const SCENES = [
  { icon: "account-check", title: "1. Você se cadastra", text: "Responde as perguntas e já sabe qual benefício pedir." },
  { icon: "file-upload", title: "2. Envia os documentos", text: "Tira fotos dos documentos aqui no app. A gente confere tudo." },
  { icon: "draw-pen", title: "3. Assina a procuração", text: "Assina pelo celular, com uma selfie. Sem sair de casa." },
  { icon: "send-check", title: "4. Pedido no INSS", text: "O pedido é feito no Meu INSS e acompanhado toda semana." },
  { icon: "bell-ring", title: "5. Você é avisado", text: "Cada novidade chega no app. Só paga se o benefício for aprovado." },
];
const SCENE_MS = 5000;

function youtubeEmbed(url: string) {
  const m = url.match(/(?:youtu\.be\/|v=|shorts\/|embed\/)([A-Za-z0-9_-]{6,})/);
  return m ? `https://www.youtube.com/embed/${m[1]}?playsinline=1&rel=0` : url;
}

/** Vídeo curto da tramitação: vídeo cadastrado pela equipe ou animação narrada. */
function ProcessVideo({ url }: { url?: string }) {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(true);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(() => {
    if (url || !playing) return;
    timer.current = setInterval(() => setI((x) => (x + 1 < SCENES.length ? x + 1 : (setPlaying(false), x))), SCENE_MS);
    return () => { if (timer.current) clearInterval(timer.current); };
  }, [playing, url]);

  if (url) {
    if (Platform.OS === "web") {
      return <PrimaryButton testID="hiw-open-video" title="Assistir ao vídeo" onPress={() => Linking.openURL(url)} icon={<MaterialCommunityIcons name="play-circle" size={26} color={colors.onBrandPrimary} />} />;
    }
    return <View style={styles.video} testID="hiw-video"><WebView source={{ uri: youtubeEmbed(url) }} allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false} style={{ flex: 1 }} /></View>;
  }
  const s = SCENES[i];
  const narration = SCENES.map((x) => `${x.title}. ${x.text}`).join(" ");
  return (
    <View style={{ gap: spacing.sm }}>
      <View style={styles.video} testID="hiw-animation">
        <Animated.View key={i} entering={FadeIn.duration(400)} exiting={FadeOut.duration(200)} style={styles.scene}>
          <MaterialCommunityIcons name={s.icon as any} size={72} color={colors.onBrandPrimary} />
          <Text style={styles.sceneTitle} testID="hiw-scene-title">{s.title}</Text>
          <Text style={styles.sceneText}>{s.text}</Text>
        </Animated.View>
        <View style={styles.dots}>
          {SCENES.map((_, k) => <View key={k} style={[styles.dot, k <= i && styles.dotOn]} />)}
        </View>
      </View>
      <View style={styles.controls}>
        <Pressable testID="hiw-prev" accessibilityLabel="Voltar cena" style={styles.ctrl} onPress={() => setI((x) => Math.max(0, x - 1))}><MaterialCommunityIcons name="skip-previous" size={30} color={colors.brandPrimary} /></Pressable>
        <Pressable testID="hiw-play" accessibilityLabel={playing ? "Pausar" : i === SCENES.length - 1 ? "Assistir de novo" : "Continuar"} style={styles.ctrl} onPress={() => { if (!playing && i === SCENES.length - 1) setI(0); setPlaying(!playing); }}>
          <MaterialCommunityIcons name={playing ? "pause" : "play"} size={30} color={colors.brandPrimary} />
        </Pressable>
        <Pressable testID="hiw-next" accessibilityLabel="Próxima cena" style={styles.ctrl} onPress={() => setI((x) => Math.min(SCENES.length - 1, x + 1))}><MaterialCommunityIcons name="skip-next" size={30} color={colors.brandPrimary} /></Pressable>
        <ListenButton text={narration} testID="hiw-listen" />
      </View>
    </View>
  );
}

export default function HowItWorks() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const cfg = useConfig();
  const ps = cfg?.fee_self_pct ?? 10;
  const pl = cfg?.fee_lawyer_pct ?? 30;
  const n = cfg?.installments ?? 12;
  const money = (v: number) => v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  return (
    <View style={styles.root}>
      <ScreenHeader title="Como funciona" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <Text style={styles.h}>Veja como seu pedido anda</Text>
        <ProcessVideo url={cfg?.process_video_url || undefined} />

        <Text style={styles.h}>Quanto custa</Text>
        <Text style={styles.text}>Você só paga se o benefício for aprovado e você receber.</Text>
        <Plan testID="hiw-plan-self" icon="cellphone-check" title="Com a ajuda do App" pct={ps} n={n}
          items={["O app te guia em cada passo", "Conferimos seus documentos", "Avisos do andamento toda semana"]}
          example={`R$ ${money(6000 * ps / 100)} + ${n}x de R$ ${money(1500 * ps / 100)}`} />
        <Plan testID="hiw-plan-lawyer" icon="scale-balance" title="App + apoio jurídico" pct={pl} n={n} highlight
          items={["Tudo do plano anterior", "Advogado cuida do seu pedido", "Reunião pelo Google Meet", "Recurso se o INSS negar"]}
          example={`R$ ${money(6000 * pl / 100)} + ${n}x de R$ ${money(1500 * pl / 100)}`} />
        <Text style={styles.small}>Exemplo: atrasados de R$ 6.000 e benefício de R$ 1.500 por mês.</Text>

        <Text style={styles.h}>Qual você escolhe?</Text>
        <PrimaryButton testID="hiw-choose-lawyer" title={`Quero apoio jurídico (${pl}%)`} onPress={() => router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "1" } })}
          icon={<MaterialCommunityIcons name="scale-balance" size={26} color={colors.onBrandPrimary} />} />
        <PrimaryButton testID="hiw-choose-self" title={`Só a ajuda do App (${ps}%)`} variant="secondary" onPress={() => router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "0" } })} />
        <HelpButton step="Escolha do plano" compact testID="hiw-help" />
      </ScrollView>
    </View>
  );
}

function Plan({ icon, title, pct, n, items, example, highlight, testID }: { icon: any; title: string; pct: number; n: number; items: string[]; example: string; highlight?: boolean; testID: string }) {
  return (
    <View style={[styles.plan, highlight && styles.planOn]} testID={testID}>
      <View style={styles.row}>
        <MaterialCommunityIcons name={icon} size={32} color={colors.brandPrimary} />
        <Text style={styles.planTitle}>{title}</Text>
        <Text style={styles.pct}>{pct}%</Text>
      </View>
      <Text style={styles.text}>{pct}% dos atrasados + {pct}% de {n} mensalidades</Text>
      {items.map((t) => <View key={t} style={styles.row}><MaterialCommunityIcons name="check" size={22} color={colors.success} /><Text style={styles.text}>{t}</Text></View>)}
      <Text style={styles.example}>Exemplo: {example}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26, flexShrink: 1 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  video: { height: 240, borderRadius: radius.lg, overflow: "hidden", backgroundColor: colors.brandPrimary },
  scene: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.sm, padding: spacing.lg },
  sceneTitle: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800", textAlign: "center" },
  sceneText: { color: colors.onBrandPrimary, fontSize: fontSize.base, textAlign: "center", lineHeight: 26 },
  dots: { flexDirection: "row", gap: 6, justifyContent: "center", paddingBottom: spacing.sm },
  dot: { width: 28, height: 6, borderRadius: 3, backgroundColor: colors.brandTertiary, opacity: 0.4 },
  dotOn: { opacity: 1 },
  controls: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  ctrl: { width: 52, height: 52, borderRadius: 26, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  plan: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: 6 },
  planOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  planTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  pct: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  example: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
