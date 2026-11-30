import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useRouter } from "expo-router";
import {
  useAudioRecorder, useAudioRecorderState, RecordingPresets,
  getRecordingPermissionsAsync, requestRecordingPermissionsAsync, setAudioModeAsync,
} from "expo-audio";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { LegalOfferBubble } from "@/src/components/LegalOfferBubble";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

type Phase = "idle" | "listening" | "thinking" | "done";
type Result = { benefit_key: string; benefit_name: string; resposta_falada: string; documentos_necessarios: string[]; proximos_passos: string[]; transcricao: string };

export default function Voice() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recState = useAudioRecorderState(recorder, 250);
  const [phase, setPhase] = useState<Phase>("idle");
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [denied, setDenied] = useState(false);
  const [typed, setTyped] = useState("");
  const preparing = useRef(false);
  const watchdog = useRef<any>(null);

  useEffect(() => { setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => {}); }, []);

  useFocusEffect(useCallback(() => () => {
    if (watchdog.current) clearTimeout(watchdog.current);
    try { if (recorder.isRecording) recorder.stop().catch(() => {}); } catch {}
  }, [recorder]));

  const analyze = async (text: string) => {
    setPhase("thinking");
    try {
      const r = await api<Result>("/voice/analyze", { method: "POST", body: JSON.stringify({ text }) });
      setResult(r); setPhase("done");
    } catch { setError("Não consegui entender agora. Tente de novo."); setPhase("idle"); }
  };

  const start = async () => {
    if (preparing.current || phase === "listening") return;
    setError(null); setResult(null);
    let perm = await getRecordingPermissionsAsync();
    if (!perm.granted && perm.canAskAgain) perm = await requestRecordingPermissionsAsync();
    if (!perm.granted) { setDenied(true); return; }
    setDenied(false);
    preparing.current = true;
    try {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      setPhase("listening");
      watchdog.current = setTimeout(() => stop(), 120000);
    } catch { setError("Não foi possível usar o microfone."); setPhase("idle"); }
    finally { preparing.current = false; }
  };

  const stop = async () => {
    if (watchdog.current) clearTimeout(watchdog.current);
    try { await recorder.stop(); } catch {}
    await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    const uri = recorder.uri;
    if (!uri) { setPhase("idle"); setError("Não gravou nada. Tente de novo."); return; }
    setPhase("thinking");
    try {
      const token = await getToken();
      const res = await uploadForm(`${API_URL}/api/voice/transcribe`, {
        headers: { Authorization: `Bearer ${token}` },
        files: { audio: { uri, name: "gravacao.m4a", mimeType: "audio/m4a" } },
      });
      if (!res.ok) throw new Error(String(res.status));
      const { text } = await res.json();
      if (!text) { setPhase("idle"); setError("Não ouvi direito. Fale um pouco mais perto do celular."); return; }
      await analyze(text);
    } catch { setPhase("idle"); setError("Não consegui ouvir o áudio. Tente de novo."); }
  };

  const secs = Math.floor((recState.durationMillis || 0) / 1000);

  return (
    <View style={styles.root}>
      <ScreenHeader title="Falar com o atendente" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {!result && (
            <>
              <Text style={styles.lead}>Toque no botão azul e conte o que está acontecendo. Ex: “Tenho problema na coluna e não consigo trabalhar”.</Text>
              <View style={styles.micWrap}>
                {phase === "thinking" ? (
                  <View style={styles.thinking} testID="voice-thinking"><ActivityIndicator size="large" color={colors.brandPrimary} /><Text style={styles.thinkingText}>Entendendo o seu caso...</Text></View>
                ) : (
                  <Pressable testID={phase === "listening" ? "voice-stop" : "voice-start"} onPress={phase === "listening" ? stop : start}
                    style={[styles.mic, phase === "listening" && { backgroundColor: colors.error }]}>
                    <MaterialCommunityIcons name={phase === "listening" ? "stop" : "microphone"} size={72} color="#FFFFFF" />
                  </Pressable>
                )}
                <Text style={styles.micLabel}>{phase === "listening" ? `Gravando... ${secs}s — toque para terminar` : phase === "thinking" ? "" : "Toque para falar"}</Text>
              </View>
              {denied ? (
                <View style={styles.permBox} testID="mic-denied">
                  <Text style={styles.permText}>Precisamos do microfone para ouvir você. Libere nas configurações do celular, ou escreva abaixo.</Text>
                  <PrimaryButton testID="mic-open-settings" title="Abrir configurações" variant="outline" onPress={() => Linking.openSettings()} />
                </View>
              ) : null}
              {error ? <Text style={styles.err} testID="voice-error">{error}</Text> : null}
              <Text style={styles.or}>ou escreva aqui:</Text>
              <TextInput testID="voice-text-input" style={styles.input} value={typed} onChangeText={setTyped} multiline placeholder="Conte o que está acontecendo..." placeholderTextColor={colors.muted} />
              <PrimaryButton testID="voice-text-send" title="Enviar" disabled={!typed.trim() || phase === "thinking"} onPress={() => analyze(typed.trim())} />
              <HelpButton step="Atendimento por voz" testID="voice-help" />
            </>
          )}

          {result && (
            <View style={{ gap: spacing.md }} testID="voice-result">
              <View style={styles.youSaid}><Text style={styles.youSaidLabel}>Você disse:</Text><Text style={styles.youSaidText}>“{result.transcricao}”</Text></View>
              <View style={styles.benefit}>
                <Text style={styles.benefitLabel}>Pedido identificado</Text>
                <Text style={styles.benefitName} testID="voice-benefit">{result.benefit_name}</Text>
              </View>
              <View style={styles.card}>
                <Text style={styles.reply}>{result.resposta_falada}</Text>
                <ListenButton text={`${result.resposta_falada} Você vai precisar enviar: ${result.documentos_necessarios.join(", ")}.`} autoPlay testID="voice-listen" />
                <ReportAnswer screen="Atendente por voz" content={`${result.resposta_falada}\nPassos: ${(result.proximos_passos || []).join(" | ")}`} testID="voice-report" />
              </View>
              {result.documentos_necessarios?.length ? (
                <View style={styles.card}>
                  <Text style={styles.cardTitle}>Envie estes documentos:</Text>
                  {result.documentos_necessarios.map((d, i) => (
                    <View key={i} style={styles.docRow}><MaterialCommunityIcons name="file-document-outline" size={26} color={colors.brandPrimary} /><Text style={styles.docText}>{d}</Text></View>
                  ))}
                  <PrimaryButton testID="voice-go-docs" title="Enviar documentos agora" onPress={() => router.push("/documents")} icon={<MaterialCommunityIcons name="camera" size={26} color="#FFFFFF" />} />
                </View>
              ) : null}
              {result.proximos_passos?.length ? (
                <View style={styles.card}>
                  <Text style={styles.cardTitle}>Próximos passos:</Text>
                  {result.proximos_passos.map((p, i) => <Text key={i} style={styles.docText}>{i + 1}. {p}</Text>)}
                </View>
              ) : null}
              <PrimaryButton testID="voice-adhesion" title="Ver advogados e médicos cadastrados" variant="secondary" onPress={() => router.push("/profissionais" as any)} />
              <PrimaryButton testID="voice-again" title="Falar de novo" variant="outline" onPress={() => { setResult(null); setPhase("idle"); setTyped(""); }} />
              <HelpButton step={`Resultado por voz: ${result.benefit_name}`} testID="voice-result-help" />
            </View>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
      {!result ? <LegalOfferBubble /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32 },
  micWrap: { alignItems: "center", gap: spacing.md, paddingVertical: spacing.lg },
  mic: { width: 160, height: 160, borderRadius: 80, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  micLabel: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  thinking: { width: 160, height: 160, borderRadius: 80, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center", gap: 8, padding: spacing.md },
  thinkingText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandTertiary, textAlign: "center" },
  permBox: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, gap: spacing.sm },
  permText: { fontSize: fontSize.base, color: colors.onSurface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  or: { fontSize: fontSize.base, color: colors.muted, textAlign: "center" },
  input: { minHeight: 110, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  youSaid: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceTertiary },
  youSaidLabel: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  youSaidText: { fontSize: fontSize.base, color: colors.onSurface, fontStyle: "italic" },
  benefit: { padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  benefitLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "600" },
  benefitName: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "stretch" },
  cardTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  reply: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32 },
  docRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  docText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
