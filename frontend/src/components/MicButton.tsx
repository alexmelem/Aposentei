import { useRef, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useAudioRecorder, RecordingPresets, getRecordingPermissionsAsync, requestRecordingPermissionsAsync, setAudioModeAsync } from "expo-audio";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

/** Botão de microfone: grava, transcreve e devolve o texto falado. */
export function MicButton({ onText, onRecorded, label = "Responder falando", testID = "mic" }: { onText: (t: string) => void; onRecorded?: (uri: string) => void; label?: string; testID?: string }) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [phase, setPhase] = useState<"idle" | "rec" | "busy">("idle");
  const [why, setWhy] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const timer = useRef<any>(null);

  const start = async () => {
    setErr(null);
    let perm = await getRecordingPermissionsAsync();
    if (!perm.granted) {
      if (!perm.canAskAgain) { setBlocked(true); return; }
      if (!why) { setWhy(true); return; }
      perm = await requestRecordingPermissionsAsync();
      if (!perm.granted) { setBlocked(!perm.canAskAgain); return; }
    }
    setWhy(false); setBlocked(false);
    try {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      setPhase("rec");
      timer.current = setTimeout(stop, 60000);
    } catch { setErr("Não foi possível usar o microfone."); setPhase("idle"); }
  };

  const stop = async () => {
    if (timer.current) clearTimeout(timer.current);
    try { await recorder.stop(); } catch {}
    await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    const uri = recorder.uri;
    if (!uri) { setPhase("idle"); return; }
    setPhase("busy");
    onRecorded?.(uri);
    try {
      const token = await getToken();
      const res = await uploadForm(`${API_URL}/api/voice/transcribe`, { headers: { Authorization: `Bearer ${token}` }, files: { audio: Platform.OS === "web" ? { uri, name: "resposta.webm", mimeType: "audio/webm" } : { uri, name: "resposta.m4a", mimeType: "audio/m4a" } } });
      const { text } = await res.json();
      if (text) onText(text); else setErr("Não ouvi direito. Fale mais perto do celular.");
    } catch { setErr("Não consegui ouvir o áudio. Tente de novo."); } finally { setPhase("idle"); }
  };

  return (
    <View style={{ gap: spacing.xs }}>
      <Pressable testID={testID} onPress={phase === "rec" ? stop : start} disabled={phase === "busy"} accessibilityLabel={phase === "rec" ? "Parar e enviar" : "Responder falando"}
        style={[styles.btn, phase === "rec" && { backgroundColor: colors.error }]}>
        {phase === "busy" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <MaterialCommunityIcons name={phase === "rec" ? "stop" : "microphone"} size={28} color={colors.onBrandPrimary} />}
        <Text style={styles.btnText}>{phase === "rec" ? "Parar e enviar" : phase === "busy" ? "Ouvindo sua resposta..." : label}</Text>
      </Pressable>
      {why ? (
        <View style={styles.box} testID={`${testID}-why`}>
          <Text style={styles.small}>Para responder falando, o app precisa usar o microfone. Toque no microfone de novo para permitir.</Text>
        </View>
      ) : null}
      {blocked ? (
        <View style={styles.box} testID={`${testID}-blocked`}>
          <Text style={styles.small}>O microfone está bloqueado. Libere nas configurações do celular.</Text>
          <Pressable testID={`${testID}-settings`} onPress={() => Linking.openSettings()} style={styles.link}><Text style={styles.linkText}>Abrir configurações</Text></Pressable>
        </View>
      ) : null}
      {err ? <Text style={[styles.small, { color: colors.error }]}>{err}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  btn: { flexDirection: "row", gap: spacing.sm, minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnText: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  small: { fontSize: fontSize.sm, color: colors.muted },
  box: { padding: spacing.sm, borderRadius: radius.sm, borderWidth: 2, borderColor: colors.warning, gap: spacing.xs },
  link: { minHeight: 44, justifyContent: "center" },
  linkText: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
});
