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

type Day = { date: string; label?: string; slots: { start: string; label?: string }[] };

/** Advogado conversa com o cliente e pode marcar reunião por vídeo sem custo. */
export default function LawyerChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const [days, setDays] = useState<Day[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const openSlots = async () => {
    setMsg(null);
    if (days) { setDays(null); return; }
    try { setDays(await api<Day[]>("/lawyer/slots")); } catch { setMsg("Não foi possível carregar os horários."); }
  };
  const book = async (start: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/lawyer/clients/${id}/meeting`, { method: "POST", body: JSON.stringify({ slot_start: start }) }); setDays(null); setReload((n) => n + 1); setMsg("Reunião sem custo marcada. O cliente foi avisado."); }
    catch { setMsg("Esse horário não está mais livre. Escolha outro."); } finally { setBusy(false); }
  };
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Chat com o cliente" />
      <View style={styles.bar}>
        <PrimaryButton testID="lawyer-free-meeting" title={days ? "Fechar horários" : "Marcar reunião sem custo"} variant="outline" onPress={openSlots} />
        {msg ? <Text style={styles.msg} testID="lawyer-meeting-msg">{msg}</Text> : null}
        {days ? (
          <ScrollView style={{ maxHeight: 220 }} contentContainerStyle={{ gap: spacing.xs }} testID="lawyer-slots">
            {days.map((d) => (
              <View key={d.date} style={{ gap: 4 }}>
                <Text style={styles.day}>{d.label || d.date}</Text>
                <View style={styles.slots}>
                  {d.slots.map((s) => (
                    <Pressable key={s.start} testID={`lawyer-slot-${s.start}`} disabled={busy} onPress={() => book(s.start)} style={styles.slot}>
                      <Text style={styles.slotT}>{s.label || new Date(s.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            ))}
          </ScrollView>
        ) : null}
      </View>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId={String(id)} base="/legal-chat" kind="legal" reloadKey={reload} />
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  bar: { paddingHorizontal: spacing.md, paddingBottom: spacing.sm, gap: spacing.xs },
  msg: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  day: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  slots: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  slot: { minHeight: 44, minWidth: 72, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  slotT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
