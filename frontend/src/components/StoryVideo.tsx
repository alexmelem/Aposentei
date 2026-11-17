import { useEffect, useRef, useState } from "react";
import { Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";
import Animated, { FadeIn, FadeOut, ZoomIn } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "./PrimaryButton";
import { ListenButton } from "./ListenButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type Scene = { icon: string; title: string; text: string };
const SCENE_MS = 5000;

function youtubeEmbed(url: string) {
  const m = url.match(/(?:youtu\.be\/|v=|shorts\/|embed\/)([A-Za-z0-9_-]{6,})/);
  return m ? `https://www.youtube.com/embed/${m[1]}?playsinline=1&rel=0` : url;
}

/** Vídeo curto: vídeo cadastrado pela equipe (url) ou animação narrada em cenas. */
export function StoryVideo({ scenes, url, testID = "hiw", variant = "blue" }: { scenes: Scene[]; url?: string; testID?: string; variant?: "blue" | "yellow" }) {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(true);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(() => {
    if (url || !playing) return;
    timer.current = setInterval(() => setI((x) => (x + 1 < scenes.length ? x + 1 : (setPlaying(false), x))), SCENE_MS);
    return () => { if (timer.current) clearInterval(timer.current); };
  }, [playing, url, scenes.length]);

  if (url) {
    if (Platform.OS === "web") {
      return <PrimaryButton testID={`${testID}-open-video`} title="Assistir ao vídeo" onPress={() => Linking.openURL(url)} icon={<MaterialCommunityIcons name="play-circle" size={26} color={colors.onBrandPrimary} />} />;
    }
    return <View style={styles.video} testID={`${testID}-video`}><WebView source={{ uri: youtubeEmbed(url) }} allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false} style={{ flex: 1 }} /></View>;
  }
  const s = scenes[i];
  const yellow = variant === "yellow";
  const fg = yellow ? colors.onAccent : colors.onBrandPrimary;
  const narration = scenes.map((x) => `${x.title}. ${x.text}`).join(" ");
  return (
    <View style={{ gap: spacing.sm }}>
      <View style={[styles.video, yellow && styles.videoYellow]} testID={`${testID}-animation`}>
        <Animated.View key={i} entering={FadeIn.duration(400)} exiting={FadeOut.duration(200)} style={styles.scene}>
          <Animated.View entering={ZoomIn.duration(500)}><MaterialCommunityIcons name={s.icon as any} size={72} color={fg} /></Animated.View>
          <Text style={[styles.sceneTitle, { color: fg }]} testID={`${testID}-scene-title`}>{s.title}</Text>
          <Text style={[styles.sceneText, { color: fg }]}>{s.text}</Text>
        </Animated.View>
        <View style={styles.dots}>
          {scenes.map((_, k) => <View key={k} style={[styles.dot, { backgroundColor: fg }, k <= i && styles.dotOn]} />)}
        </View>
      </View>
      <View style={styles.controls}>
        <Pressable testID={`${testID}-prev`} accessibilityLabel="Voltar cena" disabled={i === 0} style={[styles.ctrl, i === 0 && { opacity: 0.35 }]} onPress={() => setI((x) => Math.max(0, x - 1))}><MaterialCommunityIcons name="skip-previous" size={30} color={colors.brandPrimary} /></Pressable>
        <Pressable testID={`${testID}-play`} accessibilityLabel={playing ? "Pausar" : i === scenes.length - 1 ? "Assistir de novo" : "Continuar"} style={styles.ctrl}
          onPress={() => { if (!playing && i === scenes.length - 1) setI(0); setPlaying(!playing); }}>
          <MaterialCommunityIcons name={playing ? "pause" : "play"} size={30} color={colors.brandPrimary} />
        </Pressable>
        <Pressable testID={`${testID}-next`} accessibilityLabel="Próxima cena" style={styles.ctrl} onPress={() => setI((x) => Math.min(scenes.length - 1, x + 1))}><MaterialCommunityIcons name="skip-next" size={30} color={colors.brandPrimary} /></Pressable>
        <ListenButton text={narration} testID={`${testID}-listen`} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  video: { height: 240, borderRadius: radius.lg, overflow: "hidden", backgroundColor: colors.brandPrimary },
  videoYellow: { backgroundColor: colors.accent, borderWidth: 3, borderColor: colors.onAccent },
  scene: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.sm, padding: spacing.lg },
  sceneTitle: { fontSize: fontSize.xl, fontWeight: "800", textAlign: "center" },
  sceneText: { fontSize: fontSize.base, textAlign: "center", lineHeight: 26 },
  dots: { flexDirection: "row", gap: 6, justifyContent: "center", paddingBottom: spacing.sm },
  dot: { width: 28, height: 6, borderRadius: 3, opacity: 0.3 },
  dotOn: { opacity: 1 },
  controls: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  ctrl: { width: 52, height: 52, borderRadius: 26, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
});

/** Cenas do vídeo "Como funciona o pagamento". */
export const PAYMENT_SCENES: Scene[] = [
  { icon: "cash-remove", title: "Hoje: R$ 0", text: "Você não paga nada para começar. Nem taxa, nem entrada." },
  { icon: "send-clock", title: "O INSS analisa", text: "Enquanto o INSS decide, você também não paga nada." },
  { icon: "close-circle", title: "INSS negou?", text: "Você não paga nada. Fica isento de qualquer custo." },
  { icon: "check-decagram", title: "INSS aprovou!", text: "Só então começa o pagamento combinado, por boleto ou PIX." },
  { icon: "sale", title: "Desconto extra", text: "Autorize o desconto automático no benefício: sem boletos e parcelas 10% mais baratas." },
];
