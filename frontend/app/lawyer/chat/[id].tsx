import { useEffect, useState } from "react";
import { Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ProcuracaoCard } from "@/src/components/ProcuracaoCard";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedChat } from "@/src/components/MedChat";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const SEEN = new Set<string>(); // resumo abre sozinho na 1ª vez que o advogado abre o chat do cliente (nesta sessão)
const READY_MSGS = ["RG e CPF (frente e verso)", "Comprovante de residência atualizado", "Carteira de trabalho (todas as páginas com registro)", "Extrato do CNIS (Meu INSS)",
  "Carta de indeferimento do pedido", "Laudos e atestados médicos", "PPP (Perfil Profissiográfico Previdenciário)", "Certidão de nascimento, casamento ou óbito"];
const readyText = (doc: string) => `Olá! Para seguir com o seu caso, preciso deste documento: ${doc}. Envie aqui no chat (foto ou PDF) ou na tela Documentos do app. Se tiver dúvida, me chame aqui.`;
type Day = { date: string; label?: string; slots: { start: string; label?: string }[] };

/** Advogado conversa com o cliente e pode marcar reunião por vídeo sem custo. */
export default function LawyerChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [days, setDays] = useState<Day[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const [picked, setPicked] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  useEffect(() => { if (!msg) return; const t = setTimeout(() => setMsg(null), 5000); return () => clearTimeout(t); }, [msg]);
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
  const folder = async () => {
    setMsg(null);
    try { const r = await api<{ url: string }>(`/legal-chat/${id}/folder-link`, { method: "POST" }); Linking.openURL(r.url); }
    catch { setMsg("Não foi possível abrir a pasta do cliente."); }
  };
  const [reqs, setReqs] = useState<{ doc: string; status: string }[]>([]);
  const [sum, setSum] = useState<any>(null);
  const [sumOpen, setSumOpen] = useState(false);
  useEffect(() => { if (id && !SEEN.has(String(id))) { SEEN.add(String(id)); openSummary(); } }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  const openSummary = async () => { setSumOpen(true); setSum(null); try { setSum(await api(`/lawyer/clients/${id}/summary`)); } catch { setSum({ error: true }); } };
  useEffect(() => { if (ready) api<any[]>(`/lawyer/clients/${id}/doc-requests`).then(setReqs).catch(() => setReqs([])); }, [ready, id]);
  const sendReady = async (doc: string) => {
    setBusy(true); setMsg(null);
    try { await api(`/lawyer/clients/${id}/doc-request`, { method: "POST", body: JSON.stringify({ doc, text: readyText(doc) }) }); setReady(false); setReload((n) => n + 1); setMsg(`Pedido enviado: ${doc}. O cliente recebe lembrete todo dia até enviar.`); }
    catch { setMsg("Não foi possível enviar. O atendimento deste cliente pode estar encerrado."); } finally { setBusy(false); }
  };
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Chat com o cliente" />
      {id ? <ProcuracaoCard clientId={String(id)} /> : null}
      <View style={styles.bar}>
        <View style={styles.btns}>
          {([
            { k: "lawyer-summary", icon: "clipboard-text", t: "Resumo", fn: openSummary },
            { k: "lawyer-free-meeting", icon: "calendar-clock", t: "Reunião", fn: openSlots },
            { k: "lawyer-ready-toggle", icon: "file-question", t: "Pedir", fn: () => { setReady(true); setDays(null); setPicked([]); } },
            { k: "lawyer-folder", icon: "folder-account", t: "Pasta", fn: folder },
            { k: "lawyer-petition", icon: "file-document-edit", t: "Petição", fn: () => router.push(`/lawyer/petition/${id}` as any) },
          ] as const).map((b) => (
            <Pressable key={b.k} testID={b.k} onPress={b.fn} style={styles.chip} accessibilityRole="button" accessibilityLabel={b.t}>
              <MaterialCommunityIcons name={b.icon as any} size={22} color={colors.brandPrimary} />
              <Text style={styles.chipT} numberOfLines={1}>{b.t}</Text>
            </Pressable>
          ))}
        </View>
        {msg ? <Text style={styles.msg} testID="lawyer-meeting-msg">{msg}</Text> : null}
      </View>
      <Modal visible={sumOpen} transparent animationType="slide" onRequestClose={() => setSumOpen(false)}>
        <Pressable style={styles.backdrop} onPress={() => setSumOpen(false)} accessibilityLabel="Fechar" />
        <View style={[styles.sheet, { paddingBottom: insets.bottom + spacing.md, maxHeight: "85%" }]} testID="lawyer-summary-sheet">
          <View style={styles.sheetHead}>
            <Text style={styles.sheetT}>Resumo do caso</Text>
            <Pressable testID="lawyer-summary-close" onPress={() => setSumOpen(false)} style={styles.close} accessibilityLabel="Fechar"><MaterialCommunityIcons name="close" size={24} color={colors.muted} /></Pressable>
          </View>
          {!sum ? <Text style={styles.small}>Carregando…</Text> : sum.error ? <Text style={styles.small}>Não foi possível carregar o resumo.</Text> : (
            <ScrollView contentContainerStyle={{ gap: spacing.sm, paddingBottom: spacing.md }}>
              <Text style={styles.readyT}><Text style={{ fontWeight: "800" }}>{sum.name || "Cliente"}</Text>{sum.cpf ? ` · CPF ${sum.cpf}` : ""}{sum.phone ? ` · ${sum.phone}` : ""}</Text>
              <View style={styles.sumBox}>
                <Text style={styles.sumH}>Análise</Text>
                <Text style={styles.readyT}>{sum.benefit || "Sem análise feita"}{sum.eligible === false ? " (ainda sem direito)" : ""}</Text>
                {sum.explanation ? <Text style={styles.small}>{sum.explanation}</Text> : null}
                {(sum.next_steps || []).map((n: string) => <Text key={n} style={styles.small}>• {n}</Text>)}
              </View>
              {sum.pending?.length ? <View style={styles.sumBox}><Text style={styles.sumH}>Documentos pedidos e ainda não enviados</Text>{sum.pending.map((p: string) => <Text key={p} style={styles.small}>⏳ {p}</Text>)}</View> : null}
              <View style={styles.sumBox}>
                <Text style={styles.sumH}>Documentos ({sum.documents?.length || 0})</Text>
                {(sum.documents || []).map((d: any) => (
                  <View key={d.doc_id} style={{ gap: 2 }}>
                    <Text style={styles.readyT}>{d.kind} · {d.date}{d.internal ? " · interno" : ""}</Text>
                    {d.summary ? <Text style={styles.small} numberOfLines={4}>{d.summary}</Text> : <Text style={styles.small}>{d.filename}</Text>}
                  </View>
                ))}
              </View>
            </ScrollView>
          )}
        </View>
      </Modal>
      <Modal visible={ready || !!days} transparent animationType="slide" onRequestClose={() => { setReady(false); setDays(null); setPicked([]); }}>
        <Pressable style={styles.backdrop} onPress={() => { setReady(false); setDays(null); setPicked([]); }} accessibilityLabel="Fechar" />
        <View style={[styles.sheet, { paddingBottom: insets.bottom + spacing.md }]} testID={ready ? "lawyer-ready-msgs" : "lawyer-slots"}>
          <View style={styles.sheetHead}>
            <Text style={styles.sheetT}>{ready ? "Pedir documento" : "Pedir reunião gratuita"}</Text>
            <Pressable testID="lawyer-sheet-close" onPress={() => { setReady(false); setDays(null); setPicked([]); }} style={styles.close} accessibilityLabel="Fechar"><MaterialCommunityIcons name="close" size={24} color={colors.muted} /></Pressable>
          </View>
          {ready ? (
            <ScrollView style={{ maxHeight: 420 }} contentContainerStyle={{ gap: spacing.xs }}>
              {reqs.length ? <Text style={styles.small} testID="lawyer-doc-status">{reqs.slice(0, 6).map((r) => `${r.status === "pendente" ? "⏳" : r.status === "recebido" ? "✅" : "⌛"} ${r.doc}`).join("\n")}</Text> : null}
              {READY_MSGS.map((t, i) => (
                <Pressable key={t} testID={`lawyer-ready-${i}`} disabled={busy} onPress={() => sendReady(t)} style={styles.readyRow} accessibilityRole="button">
                  <Text style={styles.readyT}>{t}</Text>
                  <MaterialCommunityIcons name="send" size={20} color={colors.brandPrimary} />
                </Pressable>
              ))}
            </ScrollView>
          ) : days ? (<>
            <Text style={styles.small}>Toque em até 5 horários. O cliente escolhe o melhor.</Text>
            <ScrollView style={{ maxHeight: 360 }} contentContainerStyle={{ gap: spacing.sm }}>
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
            <PrimaryButton testID="lawyer-propose-send" title={picked.length ? `Enviar ${picked.length} horário(s)` : "Escolha os horários"} disabled={!picked.length} loading={busy} onPress={propose} />
          </>) : null}
        </View>
      </Modal>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId={String(id)} base="/legal-chat" kind="legal" reloadKey={reload} />
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  btns: { flexDirection: "row", gap: spacing.xs, paddingTop: spacing.xs },
  chip: { flex: 1, alignItems: "center", justifyContent: "center", gap: 2, minHeight: 56, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  chipT: { fontSize: 13, fontWeight: "700", color: colors.brandPrimary },
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.35)" },
  sheet: { backgroundColor: colors.surface, borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg, padding: spacing.md, gap: spacing.sm },
  sheetHead: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  sheetT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  close: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  sumBox: { gap: 4, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  sumH: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  readyRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  readyT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 22 },
  bar: { paddingHorizontal: spacing.md, paddingBottom: spacing.sm, gap: spacing.xs },
  msg: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  day: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  slots: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  slot: { minHeight: 44, minWidth: 72, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  slotT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
