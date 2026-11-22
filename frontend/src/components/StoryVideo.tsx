import { useState } from "react";
import { Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import Animated, { FadeIn, ZoomIn } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "./PrimaryButton";
import { ListenButton } from "./ListenButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type Scene = { icon: string; title: string; text: string };

function youtubeEmbed(url: string) {
  const m = url.match(/(?:youtu\.be\/|v=|shorts\/|embed\/)([A-Za-z0-9_-]{6,})/);
  return m ? `https://www.youtube.com/embed/${m[1]}?playsinline=1&rel=0` : url;
}

/** Tutorial: vídeo cadastrado pela equipe (url) ou slides que o usuário passa a cada etapa. */
export function StoryVideo({ scenes, url, testID = "hiw", variant = "blue" }: { scenes: Scene[]; url?: string; testID?: string; variant?: "blue" | "yellow" }) {
  const [i, setI] = useState(0);

  if (url) {
    if (Platform.OS === "web") {
      return <PrimaryButton testID={`${testID}-open-video`} title="Assistir ao vídeo" onPress={() => Linking.openURL(url)} icon={<MaterialCommunityIcons name="play-circle" size={26} color={colors.onBrandPrimary} />} />;
    }
    return <View style={styles.video} testID={`${testID}-video`}><WebView source={{ uri: youtubeEmbed(url) }} allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false} style={{ flex: 1 }} /></View>;
  }
  const s = scenes[i];
  const last = i === scenes.length - 1;
  const yellow = variant === "yellow";
  const fg = yellow ? colors.onAccent : colors.onBrandPrimary;
  const swipe = Gesture.Pan().activeOffsetX([-25, 25]).runOnJS(true).onEnd((e) => {
    if (e.translationX < -50) setI((x) => Math.min(scenes.length - 1, x + 1));
    else if (e.translationX > 50) setI((x) => Math.max(0, x - 1));
  });
  return (
    <View style={{ gap: spacing.sm }}>
      <GestureDetector gesture={swipe}>
        <View style={[styles.video, yellow && styles.videoYellow]} testID={`${testID}-animation`}>
          <Text style={[styles.step, { color: fg }]} testID={`${testID}-step`}>Etapa {i + 1} de {scenes.length}</Text>
          <Animated.View key={i} entering={FadeIn.duration(300)} style={styles.scene}>
            <Animated.View entering={ZoomIn.duration(400)}><MaterialCommunityIcons name={s.icon as any} size={64} color={fg} /></Animated.View>
            <Text style={[styles.sceneTitle, { color: fg }]} testID={`${testID}-scene-title`}>{s.title}</Text>
            <Text style={[styles.sceneText, { color: fg }]}>{s.text}</Text>
          </Animated.View>
          <View style={styles.dots}>
            {scenes.map((_, k) => <Pressable key={k} onPress={() => setI(k)} hitSlop={8} accessibilityLabel={`Ir para a etapa ${k + 1}`}><View style={[styles.dot, { backgroundColor: fg }, k === i && styles.dotOn]} /></Pressable>)}
          </View>
        </View>
      </GestureDetector>
      <View style={styles.controls}>
        <Pressable testID={`${testID}-prev`} accessibilityLabel="Etapa anterior" disabled={i === 0} style={[styles.navBtn, styles.navOutline, i === 0 && { opacity: 0.35 }]} onPress={() => setI((x) => Math.max(0, x - 1))}>
          <MaterialCommunityIcons name="chevron-left" size={28} color={colors.brandPrimary} />
          <Text style={styles.navOutlineT}>Voltar</Text>
        </Pressable>
        <Pressable testID={`${testID}-next`} accessibilityLabel={last ? "Ver de novo" : "Próxima etapa"} style={[styles.navBtn, styles.navFill]} onPress={() => setI((x) => (last ? 0 : x + 1))}>
          <Text style={styles.navFillT}>{last ? "Ver de novo" : "Próximo"}</Text>
          <MaterialCommunityIcons name={last ? "restart" : "chevron-right"} size={28} color={colors.onBrandPrimary} />
        </Pressable>
      </View>
      <ListenButton text={`${s.title}. ${s.text}`} testID={`${testID}-listen`} />
    </View>
  );
}

const styles = StyleSheet.create({
  video: { minHeight: 260, borderRadius: radius.lg, overflow: "hidden", backgroundColor: colors.brandPrimary },
  videoYellow: { backgroundColor: colors.accent, borderWidth: 3, borderColor: colors.onAccent },
  step: { fontSize: fontSize.sm, fontWeight: "800", textAlign: "center", paddingTop: spacing.sm, opacity: 0.9 },
  scene: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.sm, padding: spacing.lg },
  sceneTitle: { fontSize: fontSize.xl, fontWeight: "800", textAlign: "center" },
  sceneText: { fontSize: fontSize.base, textAlign: "center", lineHeight: 26 },
  dots: { flexDirection: "row", gap: 8, justifyContent: "center", paddingBottom: spacing.md },
  dot: { width: 12, height: 12, borderRadius: 6, opacity: 0.35 },
  dotOn: { width: 32, opacity: 1 },
  controls: { flexDirection: "row", gap: spacing.sm },
  navBtn: { flex: 1, minHeight: 56, borderRadius: radius.md, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 4 },
  navOutline: { borderWidth: 2, borderColor: colors.brandPrimary },
  navOutlineT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  navFill: { backgroundColor: colors.brandPrimary },
  navFillT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});

/** Cenas do vídeo "Como funciona o pagamento". */
export const PAYMENT_SCENES: Scene[] = [
  { icon: "cash-remove", title: "Hoje: R$ 0", text: "Você não paga nada para começar. Nem taxa, nem entrada." },
  { icon: "send-clock", title: "O INSS analisa", text: "Enquanto o INSS decide, você também não paga nada." },
  { icon: "close-circle", title: "INSS negou?", text: "Você não paga nada. Fica isento de qualquer custo." },
  { icon: "check-decagram", title: "INSS aprovou!", text: "Só então começa o pagamento combinado, por boleto ou PIX." },
  { icon: "sale", title: "Desconto extra", text: "Autorize o desconto automático no benefício: sem boletos e parcelas 10% mais baratas." },
];
