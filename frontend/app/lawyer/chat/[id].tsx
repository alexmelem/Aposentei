import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedChat } from "@/src/components/MedChat";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const READY_MSGS = ["RG e CPF (frente e verso)", "Comprovante de residência atualizado", "Carteira de trabalho (todas as páginas com registro)", "Extrato do CNIS (Meu INSS)",
  "Carta de indeferimento do pedido", "Laudos e atestados médicos", "PPP (Perfil Profissiográfico Previdenciário)", "Certidão de nascimento, casamento ou óbito"];
const readyText = (doc: string) => `Olá! Para seguir com o seu caso, preciso deste documento: ${doc}. Envie pelo app, na tela Documentos (foto ou PDF). Se tiver dúvida, me chame aqui.`;
type Day = { date: string; label?: string; slots: { start: string; label?: string }[] };

/** Advogado conversa com o cliente e pode marcar reunião por vídeo sem custo. */
export default function LawyerChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const [days, setDays] = useState<Day[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const [picked, setPicked] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const openSlots = async () => {
    setMsg(null); setReady(false);
    if (days) { setDays(null); setPicked([]); return; }
    try { setDays(await api<Day[]>("/lawyer/slots")); } catch { setMsg("Não foi possível carregar os horários."); }
  };
  const toggle = (start: string) => setPicked((p) => (p.includes(start) ? p.filter((x) => x !== start) : p.length >= 5 ? p : [...p, start]));
  const propose = async () => {
    setBusy(true); setMsg(null);
    try { await api(`/lawyer/clients/${id}/meeting-proposal`, { method: "POST", body: JSON.stringify({ slots: picked }) }); setDays(null); setPicked([]); setReload((n) => n + 1); setMsg("Horários enviados. O cliente foi avisado e vai escolher o melhor."); }
    catch (e: any) { setMsg(String(e?.message || "").includes("horario_ocupado") ? "Um dos horários acabou de ser ocupado. Abra os horários de novo." : "Não foi possível enviar os horários. Tente de novo."); } finally { setBusy(false); }
  };
  const sendReady = async (doc: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/legal-chat/${id}/messages`, { method: "POST", body: JSON.stringify({ text: readyText(doc) }) }); setReady(false); setReload((n) => n + 1); setMsg(`Pedido enviado: ${doc}.`); }
    catch { setMsg("Não foi possível enviar. O plano do cliente pode estar inativo."); } finally { setBusy(false); }
  };
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Chat com o cliente" />
      <View style={styles.bar}>
        <View style={styles.btns}>
          <View style={{ flex: 1 }}><PrimaryButton testID="lawyer-free-meeting" title={days ? "Fechar" : "Reunião grátis"} variant="outline" onPress={openSlots} /></View>
          <View style={{ flex: 1 }}><PrimaryButton testID="lawyer-ready-toggle" title={ready ? "Fechar" : "Pedir documento"} variant="outline" onPress={() => { setReady(!ready); setDays(null); setPicked([]); }} /></View>
        </View>
        {ready ? (
          <ScrollView style={{ maxHeight: 150 }} contentContainerStyle={styles.slots} testID="lawyer-ready-msgs">
            {READY_MSGS.map((t, i) => (
              <Pressable key={t} testID={`lawyer-ready-${i}`} disabled={busy} onPress={() => sendReady(t)} style={[styles.slot, { minWidth: 0 }]} accessibilityRole="button">
                <Text style={styles.slotT}>{t}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : null}
        {days ? <Text style={styles.msg}>Toque em até 5 horários. O cliente escolhe o melhor.</Text> : null}
        {msg ? <Text style={styles.msg} testID="lawyer-meeting-msg">{msg}</Text> : null}
        {days ? (
          <ScrollView style={{ maxHeight: 150 }} contentContainerStyle={{ gap: spacing.xs }} testID="lawyer-slots">
            {days.map((d) => (
              <View key={d.date} style={{ gap: 4 }}>
                <Text style={styles.day}>{d.label || d.date}</Text>
                <View style={styles.slots}>
                  {d.slots.map((s) => (
                    <Pressable key={s.start} testID={`lawyer-slot-${s.start}`} disabled={busy} onPress={() => toggle(s.start)} style={[styles.slot, picked.includes(s.start) && { backgroundColor: colors.brandPrimary }]}>
                      <Text style={[styles.slotT, picked.includes(s.start) && { color: colors.onBrandPrimary }]}>{s.label || new Date(s.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            ))}
          </ScrollView>
        ) : null}
        {days && picked.length ? <PrimaryButton testID="lawyer-propose-send" title={`Enviar ${picked.length} horário(s) ao cliente`} loading={busy} onPress={propose} /> : null}
      </View>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId={String(id)} base="/legal-chat" kind="legal" reloadKey={reload} />
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  btns: { flexDirection: "row", gap: spacing.sm },
  bar: { paddingHorizontal: spacing.md, paddingBottom: spacing.sm, gap: spacing.xs },
  msg: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  day: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  slots: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  slot: { minHeight: 44, minWidth: 72, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  slotT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
