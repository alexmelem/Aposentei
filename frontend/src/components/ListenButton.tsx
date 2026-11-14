import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";
import { createAudioPlayer, setAudioModeAsync, AudioPlayer } from "expo-audio";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, radius } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";

/** "Ouvir" button: plays the text aloud using AI voice (TTS). */
export function ListenButton({ text, testID, autoPlay }: { text: string; testID?: string; autoPlay?: boolean }) {
  const [state, setState] = useState<"idle" | "loading" | "playing">("idle");
  const player = useRef<AudioPlayer | null>(null);

  const stop = () => {
    try { player.current?.pause(); player.current?.remove(); } catch {}
    player.current = null;
    setState("idle");
  };

  const play = async () => {
    if (state !== "idle") return stop();
    setState("loading");
    try {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false });
      const token = await getToken();
      const uri = `${API_URL}/api/voice/tts?text=${encodeURIComponent(text.slice(0, 1800))}&token=${encodeURIComponent(token || "")}`;
      const p = createAudioPlayer({ uri });
      player.current = p;
      p.addListener("playbackStatusUpdate", (s: any) => {
        if (s.isLoaded && s.playing) setState("playing");
        if (s.didJustFinish) stop();
      });
      p.play();
    } catch { stop(); }
  };

  useEffect(() => { if (autoPlay && text) play(); return () => stop(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Pressable testID={testID} onPress={play} style={styles.btn} accessibilityLabel="Ouvir">
      {state === "loading" ? <ActivityIndicator color={colors.onBrandSecondary} /> :
        <MaterialCommunityIcons name={state === "playing" ? "stop" : "volume-high"} size={24} color={colors.onBrandSecondary} />}
      <Text style={styles.text}>{state === "playing" ? "Parar" : "Ouvir"}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.brandSecondary, paddingHorizontal: 16, minHeight: 48, borderRadius: radius.pill },
  text: { color: colors.onBrandSecondary, fontSize: 16, fontWeight: "700" },
});
