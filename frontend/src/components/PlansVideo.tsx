import { Platform, StyleSheet, Text, View } from "react-native";
import { useVideoPlayer, VideoView } from "expo-video";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL } from "@/src/utils/api";

const SRC = `${API_URL}/api/media/aposentei_planos_30s.mp4`;

/** Vídeo comercial de 30 segundos com os planos e as principais diferenças (mostrado na escolha/pagamento do plano). */
export function PlansVideo() {
  const player = useVideoPlayer(SRC, (p) => { p.loop = false; p.muted = false; });
  return (
    <View style={styles.box} testID="plans-video">
      <Text style={styles.h}>Veja em 30 segundos a diferença entre os planos</Text>
      <VideoView player={player} style={styles.video} nativeControls contentFit="contain" allowsFullscreen
        {...(Platform.OS === "web" ? {} : { allowsPictureInPicture: false })} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  video: { width: "100%", height: 360, borderRadius: radius.md, backgroundColor: "#000000" },
});
