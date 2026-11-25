import { useEffect, useState } from "react";
import { Platform, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { SlotPicker, PickedSlot } from "@/src/components/SlotPicker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { MicButton } from "@/src/components/MicButton";
import { useConfig } from "@/src/utils/config";

export default function Help() {
  const { step, reschedule, purpose } = useLocalSearchParams<{ step?: string; reschedule?: string; purpose?: string }>();
  const duvidas = purpose === "duvidas" && !reschedule;
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const cfg = useConfig();
  const [slot, setSlot] = useState<PickedSlot>(null);
  const [note, setNote] = useState("");
  const [audioSent, setAudioSent] = useState(false);
  const sendAudio = async (uri: string) => {
    try {
      const t = await getToken();
      const web = Platform.OS === "web";
      const r = await uploadForm(`${API_URL}/api/upload`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind: "audio_agendamento" },
        files: { file: { uri, name: web ? "audio-agendamento.webm" : "audio-agendamento.m4a", mimeType: web ? "audio/webm" : "audio/m4a" } } });
      if (r.ok) setAudioSent(true);
    } catch {}
  };
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [elig, setElig] = useState<any>(null);
  useEffect(() => {
    if (duvidas) { setElig({ eligible: true }); return; }
    api("/meeting-eligibility").then(setElig).catch(() => setElig({ eligible: false, reason: "erro" }));
  }, [duvidas]);
  const msg = duvidas
    ? "Converse com a nossa equipe por vídeo e tire todas as suas dúvidas sobre os planos e a contratação, sem compromisso. Escolha o melhor dia e horário."
    : cfg?.help_message || "Todas as suas informações e documentos serão encaminhados para um advogado da nossa equipe. Ele vai entrar em contato com você no dia e horário que você escolher.";

  const confirm = async () => {
    if (!slot) return setError("Escolha o dia e o horário.");
    setError(null); setSaving(true);
    try {
      if (reschedule) await api(`/appointments/${reschedule}/reschedule`, { method: "POST", body: JSON.stringify({ slot_start: slot.start }) });
      else await api("/help-requests", { method: "POST", body: JSON.stringify({ step: duvidas ? "Dúvidas sobre a contratação" : step || "Pedido no INSS", slot_start: slot.start, note: note.trim() || undefined, purpose: duvidas ? "duvidas" : undefined }) });
      setDone(slot.label);
    } catch (e: any) {
      if (String(e.message).includes("horario_indisponivel")) { setError("Esse horário acabou de ser ocupado. Escolha outro."); setReload((r) => r + 1); }
      else if (String(e.message).includes("duvidas_ja_agendada")) setError("Você já tem uma conversa marcada para tirar dúvidas. Veja em Minhas reuniões.");
      else if (String(e.message).includes("reuniao_nao_paga")) setError("No Plano Jurídico, a reunião por vídeo custa R$ 150,00. Pague em Meu advogado e depois escolha o horário.");
      else if (String(e.message).includes("falta_assinatura")) setError("Assine o contrato antes de marcar a reunião com advogado.");
      else setError("Não foi possível agendar. Tente de novo.");
    } finally { setSaving(false); }
  };

  if (!elig) return <View style={styles.root}><ScreenHeader title="Reunião com advogado" /></View>;

  if (elig.eligible && elig.legal_unpaid && !duvidas && !reschedule) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Reunião com advogado" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="help-legal-unpaid">
          <Text style={{ fontSize: 20, fontWeight: "800", color: colors.onSurface }}>Primeiro, pague a reunião</Text>
          <Text style={{ fontSize: 18, color: colors.onSurface, lineHeight: 26 }}>No Plano Jurídico, o chat com o advogado é sempre gratuito. A reunião por vídeo custa R$ 150,00 (PIX ou cartão em até 3 vezes). Depois do pagamento, você volta aqui e escolhe o horário.</Text>
          <PrimaryButton testID="help-legal-pay" title="Ir para Meu advogado" onPress={() => router.replace("/juridico" as any)} />
        </ScrollView>
      </View>
    );
  }

  if (!elig.eligible) {
    const needAnalysis = elig.reason === "falta_analise";
    const needSign = elig.reason === "falta_assinatura";
    const t = needAnalysis
      ? "A reunião com advogado é marcada depois da análise do seu benefício. Faça a análise primeiro."
      : needSign
        ? "Falta pouco! Envie seus documentos e assine o contrato. Logo depois da assinatura você escolhe a data da reunião com o advogado."
        : "A reunião com advogado faz parte do apoio jurídico. Contrate o apoio jurídico e aceite os termos para escolher a data.";
    return (
      <View style={styles.root}>
        <ScreenHeader title="Reunião com advogado" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
          <View style={styles.doneBox} testID="help-locked">
            <MaterialCommunityIcons name="lock-clock" size={56} color={colors.brandPrimary} />
            <Text style={styles.doneText}>{t}</Text>
            <ListenButton text={t} testID="help-locked-listen" />
          </View>
          {needAnalysis
            ? <PrimaryButton testID="help-go-analysis" title="Fazer a análise" onPress={() => router.replace("/(onboarding)/quiz")} />
            : needSign
              ? <PrimaryButton testID="help-go-sign" title="Enviar documentos e assinar" onPress={() => router.replace("/fill-data")} />
              : <PrimaryButton testID="help-go-legal" title="Contratar apoio jurídico" onPress={() => router.replace({ pathname: "/(onboarding)/adhesion", params: { lawyer: "1" } })} />}
          {!needSign ? <PrimaryButton testID="help-go-doubts" title="Tirar dúvidas sobre a contratação" variant="outline" onPress={() => router.replace({ pathname: "/help", params: { purpose: "duvidas" } })} /> : null}
          <PrimaryButton testID="help-go-support" title="Tirar dúvidas com a atendente" variant="outline" onPress={() => router.replace("/support")} />
        </ScrollView>
      </View>
    );
  }

  if (done) {
    const text = reschedule ? `Reunião remarcada para ${done}. O link para entrar continua o mesmo.`
      : duvidas ? `Conversa marcada para ${done}. Nossa equipe vai tirar suas dúvidas sobre os planos e a contratação. O link para entrar fica em Minhas reuniões.`
      : `Recebemos o seu pedido de ajuda. Todas as suas informações foram encaminhadas para o advogado. Ele vai falar com você na ${done}, pelo Google Meet. Nossa equipe dará um retorno em até 2 dias úteis.`;
    return (
      <View style={styles.root}>
        <ScreenHeader title={reschedule ? "Reunião remarcada" : duvidas ? "Conversa marcada" : "Ajuda agendada"} />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
          <View style={styles.doneBox} testID="help-done">
            <MaterialCommunityIcons name="check-circle" size={64} color={colors.success} />
            <Text style={styles.doneTitle}>Pronto!</Text>
            <Text style={styles.doneText}>{text}</Text>
            <ListenButton text={text} autoPlay testID="help-done-listen" />
          </View>
          <View style={styles.tip}><MaterialCommunityIcons name="bell-ring" size={26} color={colors.brandPrimary} /><Text style={styles.tipText}>Você também verá a reunião em “Minhas reuniões”. Não precisa fazer mais nada agora.</Text></View>
          <PrimaryButton testID="help-go-home" title="Voltar ao início" onPress={() => router.replace("/(tabs)")} />
          <PrimaryButton testID="help-go-appointments" title="Minhas reuniões" variant="outline" onPress={() => (reschedule && router.canGoBack() ? router.back() : router.replace("/appointments"))} />
        </ScrollView>
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <ScreenHeader title={reschedule ? "Remarcar reunião" : duvidas ? "Tirar dúvidas sobre a contratação" : "Agendar reunião com advogado"} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {step ? <View style={styles.stepTag}><Text style={styles.stepTagText} testID="help-step">Etapa: {step}</Text></View> : null}
          <View style={styles.info}>
            <MaterialCommunityIcons name={duvidas ? "account-question" : "account-tie"} size={40} color={colors.onBrandPrimary} />
            <Text style={styles.infoText} testID="help-message">{msg}</Text>
          </View>
          <ListenButton text={msg + " Escolha abaixo o melhor dia e horário para você."} testID="help-listen" />
          <SlotPicker value={slot} onChange={setSlot} reloadKey={reload} />
          {!reschedule ? <>
            <Text style={styles.label}>Quer contar algo? (opcional)</Text>
            <TextInput testID="help-note" style={styles.input} value={note} onChangeText={setNote} multiline placeholder="Ex: não consegui anexar o laudo" placeholderTextColor={colors.muted} />
            <MicButton testID="help-mic" label="Mandar áudio" onRecorded={sendAudio} onText={(t) => setNote((n) => (n ? `${n} ${t}` : t))} />
            {audioSent ? <Text style={styles.chosen} testID="help-audio-sent">Áudio enviado para o advogado. O texto do que você falou aparece acima.</Text> : null}
          </> : null}
          {slot ? <Text style={styles.chosen} testID="help-chosen">Escolhido: {slot.label}</Text> : null}
          {error ? <Text style={styles.err} testID="help-error">{error}</Text> : null}
          <PrimaryButton testID="help-confirm" title={reschedule ? "Confirmar novo horário" : "Confirmar horário"} onPress={confirm} loading={saving} disabled={!slot}
            icon={<MaterialCommunityIcons name="calendar-check" size={26} color={colors.onBrandPrimary} />} />
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  stepTag: { alignSelf: "flex-start", backgroundColor: colors.surfaceTertiary, paddingHorizontal: spacing.sm, paddingVertical: 6, borderRadius: radius.sm },
  stepTagText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  info: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  infoText: { flex: 1, color: colors.onBrandPrimary, fontSize: fontSize.base, lineHeight: 28, fontWeight: "600" },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 90, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary, textAlignVertical: "top" },
  chosen: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandSecondary, textAlign: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  doneTitle: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  doneText: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32, textAlign: "center" },
  tip: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  tipText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
});
