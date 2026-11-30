import { useCallback, useEffect, useState } from "react";
import { Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedChat } from "@/src/components/MedChat";
import { ProcuracaoCard } from "@/src/components/ProcuracaoCard";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const oabTxt = (o: string) => (/^oab/i.test(o.trim()) ? o.trim() : `OAB ${o.trim()}`);
const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;

/** Cliente com advogado cadastrado contratado: chat permanente com o advogado (texto e áudio) e reunião por vídeo paga (R$ 150). */
export default function Juridico() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [opts, setOpts] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const onData = useCallback((x: any) => setD(x), []);
  useEffect(() => { api<any>("/legal-meetings/options").then((r) => setOpts(r.options || [])).catch(() => {}); }, []);
  const ms = (d?.meetings || []).filter((m: any) => !m.free);
  const meet = ms.find((m: any) => m.status === "pago") || ms.find((m: any) => m.status === "aguardando_pagamento");
  const lw = d?.lawyer;
  const prop = (d?.meetings || []).find((m: any) => m.status === "proposta");
  const choose = async (start: string) => {
    setBusy(-1); setErr(null); setOk(null);
    try { await api(`/legal-meetings/${prop.meeting_id}/choose`, { method: "POST", body: JSON.stringify({ slot_start: start }) }); setD({ ...d, meetings: (d.meetings || []).filter((m: any) => m.meeting_id !== prop.meeting_id) }); setOk("Reunião gratuita marcada! Veja o link em Minhas reuniões."); }
    catch (e: any) {
      const k = String(e?.message || "");
      setErr(k.includes("horario_expirado") ? "Esse horário já passou ou o atendimento não está ativo. Peça novos horários no chat." : k.includes("ja_escolhido") || k.includes("not_found") ? "Esses horários não valem mais. Peça novos horários no chat." : "Esse horário não está mais livre. Escolha outro ou peça novos horários no chat.");
    } finally { setBusy(null); }
  };
  const buy = async (n: number) => {
    setBusy(n); setErr(null);
    try {
      const m = await api<any>("/legal-meetings", { method: "POST", body: JSON.stringify({ method: n === 1 ? "pix_cartao" : "cartao", installments: n }) });
      if (m.invoice_url) Linking.openURL(m.invoice_url);
    } catch (e: any) {
      const k = String(e?.message || "");
      setErr(k.includes("cpf") ? "Complete o seu CPF no Perfil para pagar." : k.includes("reuniao_em_aberto") ? "Você já tem uma reunião paga ou aguardando pagamento." : k.includes("sem_advogado") ? "Aguarde a designação do seu advogado." : "Não foi possível gerar o pagamento. Tente de novo.");
    } finally { setBusy(null); }
  };
  const cancel = async () => {
    setBusy(0); setErr(null);
    try { await api(`/legal-meetings/${meet.meeting_id}/cancel`, { method: "POST" }); setD({ ...d, meetings: (d.meetings || []).filter((m: any) => m.meeting_id !== meet.meeting_id) }); setOpen(true); }
    catch { setErr("Não foi possível cancelar. Tente de novo."); } finally { setBusy(null); }
  };
  const ready = d?.role === "paciente" && d?.active && !d?.consent_required && !d?.awaiting_lawyer;
  const meetLabel = meet?.status === "pago" ? "Agendar" : meet?.status === "aguardando_pagamento" ? "Pagar" : "Reunião";
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Meu advogado" />
      {d?.role === "paciente" && d?.active ? (
        <View style={styles.lawyer} testID="legal-lawyer-card">
          <MaterialCommunityIcons name="scale-balance" size={22} color={colors.brandPrimary} />
          {lw?.name ? (
            <View style={{ flex: 1 }}>
              <Text style={styles.lname} testID="legal-lawyer-name" numberOfLines={2}>{lw.name}</Text>
              {lw.oab ? <Text style={styles.small} testID="legal-lawyer-oab" numberOfLines={1}>{oabTxt(lw.oab)}</Text> : null}
            </View>
          ) : (
            <Text style={[styles.small, { flex: 1 }]} testID="legal-awaiting-lawyer">A equipe está designando o seu advogado. Você será avisado quando o chat estiver ativo.</Text>
          )}
          {ready && !prop ? (
            <Pressable testID="legal-meet-open" onPress={() => setOpen(true)} style={styles.chip} accessibilityRole="button">
              <MaterialCommunityIcons name="video-outline" size={18} color={colors.brandPrimary} />
              <Text style={styles.chipT}>{meetLabel}</Text>
            </Pressable>
          ) : null}
        </View>
      ) : null}
      {ready && prop ? (
        <View style={styles.prop} testID="legal-proposal-card">
          <Text style={styles.small}><Text style={{ fontWeight: "800", color: colors.onSurface }}>Reunião gratuita:</Text> toque no melhor horário.</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
            {(prop.proposed_slots || []).map((x: string) => (
              <Pressable key={x} testID={`legal-proposal-slot-${x}`} disabled={busy !== null} onPress={() => choose(x)} style={styles.slot}>
                <Text style={styles.optT}>{new Date(x).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}</Text>
              </Pressable>
            ))}
          </ScrollView>
          {err ? <Text style={styles.err} testID="legal-proposal-error">{err}</Text> : null}
        </View>
      ) : null}
      {ok ? <Text style={styles.ok} testID="legal-meet-success">{ok}</Text> : null}
      <ProcuracaoCard />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId="me" base="/legal-chat" kind="legal" onData={onData} />
      </KeyboardAvoidingView>
      <Modal visible={open && !!ready} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
        <Pressable style={styles.backdrop} onPress={() => setOpen(false)} accessibilityLabel="Fechar" />
        <View style={[styles.sheet, { paddingBottom: insets.bottom + spacing.md }]} testID="legal-meet-card">
          <View style={styles.sheetHead}>
            <Text style={styles.name}>Reunião por vídeo</Text>
            <Pressable testID="legal-meet-close" onPress={() => setOpen(false)} style={styles.close} accessibilityLabel="Fechar"><MaterialCommunityIcons name="close" size={24} color={colors.muted} /></Pressable>
          </View>
          {meet?.status === "pago" ? (<>
            <Text style={styles.t}>Reunião paga. Agora escolha o dia e o horário.</Text>
            <PrimaryButton testID="legal-meet-schedule" title="Escolher horário" onPress={() => { setOpen(false); router.push("/help"); }} />
          </>) : meet?.status === "aguardando_pagamento" ? (<>
            <Text style={styles.t}>Aguardando o pagamento ({brl(meet.total_charged || meet.price)}).</Text>
            {meet.invoice_url ? <PrimaryButton testID="legal-meet-pay" title="Abrir pagamento" onPress={() => Linking.openURL(meet.invoice_url)} /> : null}
            <PrimaryButton testID="legal-meet-change" title="Trocar forma de pagamento" variant="outline" loading={busy === 0} onPress={cancel} />
          </>) : (<>
            <Text style={styles.small}>Custa <Text style={{ fontWeight: "800", color: colors.onSurface }}>R$ 150,00</Text> e é agendada depois do pagamento. No cartão em 2x ou 3x, a taxa do parcelamento é sua e vem na cobrança do Asaas. Se o advogado julgar necessário, ele pode pedir uma reunião gratuita.</Text>
            {opts.map((o) => (
              <Pressable key={o.n} testID={`legal-meet-opt-${o.n}`} disabled={busy !== null} onPress={() => buy(o.n)} style={styles.opt}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.optT}>{o.n === 1 ? "À vista — PIX ou cartão" : `Cartão em ${o.n}x de ${brl(o.installment)}`}</Text>
                  <Text style={styles.small}>{o.n === 1 ? `Total ${brl(o.total)}` : `Total ${brl(o.total)} (taxa ${brl(o.interest)})`}</Text>
                </View>
                <MaterialCommunityIcons name={busy === o.n ? "loading" : "chevron-right"} size={24} color={colors.brandPrimary} />
              </Pressable>
            ))}
          </>)}
          {err ? <Text style={styles.err} testID="legal-meet-error">{err}</Text> : null}
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lawyer: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginHorizontal: spacing.sm, marginTop: spacing.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  lname: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  chip: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: 12, borderRadius: radius.pill, backgroundColor: colors.surface },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  prop: { marginHorizontal: spacing.sm, marginTop: spacing.xs, gap: spacing.xs },
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.35)" },
  sheet: { backgroundColor: colors.surface, borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg, padding: spacing.md, gap: spacing.sm },
  sheetHead: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  close: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  row: { flexDirection: "row", gap: spacing.sm },
  slot: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  meet: { margin: spacing.sm, padding: spacing.sm, gap: spacing.xs, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary },
  opt: { flexDirection: "row", alignItems: "center", minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, gap: spacing.sm },
  optT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  ok: { marginHorizontal: spacing.sm, color: colors.success, fontSize: fontSize.sm, fontWeight: "700" },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
});
