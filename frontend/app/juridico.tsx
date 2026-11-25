import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedChat } from "@/src/components/MedChat";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const oabTxt = (o: string) => (/^oab/i.test(o.trim()) ? o.trim() : `OAB ${o.trim()}`);
const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;

/** Cliente do Plano Jurídico: chat permanente com o advogado (texto e áudio) e reunião por vídeo paga (R$ 150). */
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
      setErr(k.includes("horario_expirado") ? "Esse horário já passou ou o seu plano não está ativo. Peça novos horários no chat." : k.includes("ja_escolhido") || k.includes("not_found") ? "Esses horários não valem mais. Peça novos horários no chat." : "Esse horário não está mais livre. Escolha outro ou peça novos horários no chat.");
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
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Meu advogado" />
      {d?.role === "paciente" && d?.active ? (
        <View style={styles.lawyer} testID="legal-lawyer-card">
          <MaterialCommunityIcons name="scale-balance" size={22} color={colors.brandPrimary} />
          {lw?.name ? (
            <View style={{ flex: 1 }}>
              <Text style={styles.name} testID="legal-lawyer-name" numberOfLines={1}>{lw.name}</Text>
              {lw.oab ? <Text style={styles.small} testID="legal-lawyer-oab">{oabTxt(lw.oab)}</Text> : null}
            </View>
          ) : (
            <Text style={[styles.t, { flex: 1 }]} testID="legal-awaiting-lawyer">A equipe está designando o seu advogado. Você será avisado quando o chat estiver ativo.</Text>
          )}
        </View>
      ) : null}
      {d?.role === "paciente" && d?.active && !open ? (
        <Text style={[styles.small, { marginHorizontal: spacing.sm, marginTop: spacing.xs }]} testID="legal-free-meeting-info">Se o advogado julgar necessário, ele pode pedir uma reunião virtual gratuita, agendada com você.</Text>
      ) : null}
      {ready && prop ? (
        <View style={styles.meet} testID="legal-proposal-card">
          <Text style={styles.t}><Text style={{ fontWeight: "800" }}>Reunião gratuita:</Text> o seu advogado sugeriu estes horários. Toque no melhor para você.</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
            {(prop.proposed_slots || []).map((x: string) => (
              <Pressable key={x} testID={`legal-proposal-slot-${x}`} disabled={busy !== null} onPress={() => choose(x)} style={styles.slot}>
                <Text style={styles.optT}>{new Date(x).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}</Text>
              </Pressable>
            ))}
          </ScrollView>
          {err ? <Text style={styles.err} testID="legal-proposal-error">{err}</Text> : null}
        </View>
      ) : ready ? (
        <View style={styles.meet} testID="legal-meet-card">
          {meet?.status === "pago" ? (<>
            <Text style={styles.t}>Reunião paga. Escolha o dia e o horário.</Text>
            <PrimaryButton testID="legal-meet-schedule" title="Escolher horário da reunião" onPress={() => router.push("/help")} />
          </>) : meet?.status === "aguardando_pagamento" ? (<>
            <Text style={styles.t}>Aguardando o pagamento da reunião ({brl(meet.total_charged || meet.price)}).</Text>
            <View style={styles.row}>
              {meet.invoice_url ? <View style={{ flex: 1 }}><PrimaryButton testID="legal-meet-pay" title="Abrir pagamento" variant="secondary" onPress={() => Linking.openURL(meet.invoice_url)} /></View> : null}
              <View style={{ flex: 1 }}><PrimaryButton testID="legal-meet-change" title="Trocar forma" variant="outline" loading={busy === 0} onPress={cancel} /></View>
            </View>
          </>) : !open ? (
            <PrimaryButton testID="legal-meet-open" title="Quero uma reunião por vídeo (R$ 150,00)" variant="outline" onPress={() => setOpen(true)} />
          ) : (<>
            <Pressable testID="legal-meet-close" onPress={() => setOpen(false)} style={styles.close} accessibilityLabel="Fechar"><MaterialCommunityIcons name="close" size={22} color={colors.muted} /></Pressable>
            <Text style={[styles.small, { paddingRight: 40 }]}>Reunião por vídeo: <Text style={{ fontWeight: "800" }}>R$ 150,00</Text>, agendada depois do pagamento. No cartão em 2x ou 3x, a taxa do parcelamento é sua e vem na cobrança do Asaas.</Text>
            <ScrollView style={{ maxHeight: 190 }} contentContainerStyle={{ gap: spacing.xs }}>
            {opts.map((o) => (
              <Pressable key={o.n} testID={`legal-meet-opt-${o.n}`} disabled={busy !== null} onPress={() => buy(o.n)} style={styles.opt}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.optT}>{o.n === 1 ? "À vista — PIX ou cartão" : `Cartão em ${o.n}x de ${brl(o.installment)}`}</Text>
                  <Text style={styles.small}>{o.n === 1 ? `Total ${brl(o.total)}` : `Total ${brl(o.total)} (taxa do parcelamento ${brl(o.interest)})`}</Text>
                </View>
                <MaterialCommunityIcons name={busy === o.n ? "loading" : "chevron-right"} size={24} color={colors.brandPrimary} />
              </Pressable>
            ))}
            </ScrollView>
          </>)}
          {err ? <Text style={styles.err} testID="legal-meet-error">{err}</Text> : null}
        </View>
      ) : null}
      {ok ? <Text style={styles.ok} testID="legal-meet-success">{ok}</Text> : null}
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <MedChat orderId="me" base="/legal-chat" kind="legal" onData={onData} />
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lawyer: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginHorizontal: spacing.sm, marginTop: spacing.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  close: { position: "absolute", top: 4, right: 4, width: 44, height: 44, alignItems: "center", justifyContent: "center", zIndex: 1 },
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
