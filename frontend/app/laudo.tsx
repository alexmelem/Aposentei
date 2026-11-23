import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Doctor = { doctor_id: string; name: string; crm: string; specialty?: string; clinic?: string; city?: string };
type Order = { order_id: string; doctor_name: string; status: string; invoice_url?: string; scheduled_at?: string | null; meet_url?: string | null; google_event_id?: string | null };
type Offer = { doctors: Doctor[]; price: number; partners: { name: string; url: string }[]; disclaimer: string; partner_disclaimer: string; doctor_disclaimer: string; has_laudo: boolean; orders: Order[] };
type Slot = { start: string; label: string };

const STATUS: Record<string, string> = {
  aguardando_pagamento: "Aguardando o pagamento (cancela sozinho em 3 dias se não for pago)", pago: "Pago — escolha a data da consulta", agendado: "Consulta agendada",
  laudo_enviado: "Laudo enviado", medico_pago: "Concluído",
};

/** Laudo médico: enviar o laudo, ou conseguir um (médico cadastrado por R$ 150,00, ou parceiros indicados). */
export default function LaudoScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [offer, setOffer] = useState<Offer | null>(null);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const o = await api<Offer>("/laudo/offer");
      setOffer(o);
      const paid = o.orders.find((x) => x.status === "pago");
      if (paid) setSlots((await api<any[]>(`/laudo/orders/${paid.order_id}/slots`).catch(() => [])).flatMap((d: any) => (d.slots || []).map((s: any) => ({ start: s.start, label: `${d.label} — ${s.label}` }))));
    } catch { setErr("Não foi possível carregar. Tente de novo."); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const buy = async (doctor_id: string) => {
    setBusy(true); setErr(null);
    try {
      const o = await api<Order>("/laudo/orders", { method: "POST", body: JSON.stringify({ doctor_id }) });
      if (o.invoice_url) Linking.openURL(o.invoice_url);
      await load();
    } catch (e: any) {
      const m = String(e.message);
      setErr(m.includes("cpf_obrigatorio") ? "Cadastre o seu CPF em Perfil antes de contratar." : m.includes("pedido_em_aberto") ? "Você já tem um pedido de laudo em andamento." : "Não foi possível criar o pagamento. Tente de novo.");
    } finally { setBusy(false); }
  };
  const schedule = async (order_id: string, slot: Slot) => {
    setBusy(true); setErr(null);
    try { await api(`/laudo/orders/${order_id}/schedule`, { method: "POST", body: JSON.stringify({ slot_start: slot.start }) }); await load(); }
    catch { setErr("Esse horário não está disponível. Escolha outro."); } finally { setBusy(false); }
  };

  const open = offer?.orders.find((o) => ["aguardando_pagamento", "pago", "agendado"].includes(o.status));
  return (
    <View style={styles.root}>
      <ScreenHeader title="Laudo médico" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="laudo-screen">
        {!offer ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : (
          <>
            <View style={styles.box}>
              <MaterialCommunityIcons name="file-document-edit" size={40} color={colors.brandPrimary} />
              <Text style={styles.h}>Envie o seu laudo médico</Text>
              <Text style={styles.t}>Para analisar a doença, o acidente ou a deficiência, precisamos do laudo médico (com CID), exames e receitas.</Text>
              <PrimaryButton testID="laudo-send" title="Já tenho: enviar o laudo" onPress={() => router.push({ pathname: "/documents", params: { kind: "laudo" } })}
                icon={<MaterialCommunityIcons name="upload" size={26} color={colors.onBrandPrimary} />} />
            </View>

            {open ? (
              <View style={styles.order} testID="laudo-order">
                <Text style={styles.h2}>Sua consulta médica — {open.doctor_name}</Text>
                <Text style={styles.t} testID="laudo-order-status">{STATUS[open.status] || open.status}{open.scheduled_at ? `: ${new Date(open.scheduled_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}` : ""}</Text>
                {open.status === "agendado" && open.google_event_id ? <Text style={styles.t} testID="laudo-invite-note">Você vai receber o convite da consulta no seu e-mail (Google Agenda).</Text> : null}
                {open.status === "agendado" && open.meet_url ? <PrimaryButton testID="laudo-meet" title="Entrar na consulta por vídeo" variant="secondary" onPress={() => Linking.openURL(open.meet_url!)} /> : null}
                {open.status === "aguardando_pagamento" && open.invoice_url ? <PrimaryButton testID="laudo-pay" title="Pagar R$ 150,00" onPress={() => Linking.openURL(open.invoice_url!)} /> : null}
                {open.status === "pago" && !slots.length ? <Text style={styles.t} testID="laudo-no-slots">O médico ainda não abriu horários. Nossa equipe vai avisar você assim que houver datas.</Text> : null}
                {open.status === "pago" ? slots.slice(0, 16).map((s) => (
                  <Pressable key={s.start} testID={`laudo-slot-${s.start}`} disabled={busy} onPress={() => schedule(open.order_id, s)} style={styles.slot}><Text style={styles.slotT}>{s.label}</Text></Pressable>
                )) : null}
              </View>
            ) : null}

            <Text style={styles.h2}>Não tem laudo?</Text>
            {offer.doctors.length ? (
              <>
                <Text style={styles.t}>Faça uma consulta médica com um profissional parceiro e, se o médico avaliar que é o caso, receba o laudo aqui no app. Valor: <Text style={styles.b}>R$ 150,00</Text>. Depois do pagamento, você escolhe a data da consulta.</Text>
                <View style={styles.warn} testID="laudo-doctor-disclaimer"><MaterialCommunityIcons name="alert-circle" size={26} color={colors.warning} /><Text style={styles.warnT}>{offer.doctor_disclaimer}</Text></View>
                {offer.doctors.map((d) => (
                  <View key={d.doctor_id} style={styles.doctor} testID={`laudo-doctor-${d.doctor_id}`}>
                    <Text style={styles.h2}>{d.name} <Text style={styles.note}>(profissional parceiro)</Text></Text>
                    <Text style={styles.t}>CRM {d.crm}{d.specialty ? ` • ${d.specialty}` : ""}{d.clinic ? `\n${d.clinic}` : ""}{d.city ? ` — ${d.city}` : ""}</Text>
                    {!open ? <PrimaryButton testID={`laudo-buy-${d.doctor_id}`} title="Contratar consulta médica — R$ 150,00" loading={busy} onPress={() => buy(d.doctor_id)} /> : null}
                  </View>
                ))}
              </>
            ) : (
              <>
                <Text style={styles.t}>Você pode emitir o laudo online com uma destas empresas:</Text>
                {offer.partners.map((p) => (
                  <PrimaryButton key={p.name} testID={`laudo-partner-${p.name.toLowerCase()}`} title={`Abrir ${p.name}`} variant="outline" onPress={() => Linking.openURL(p.url)}
                    icon={<MaterialCommunityIcons name="open-in-new" size={24} color={colors.brandPrimary} />} />
                ))}
                <Text style={styles.note} testID="laudo-partner-disclaimer">{offer.partner_disclaimer}</Text>
              </>
            )}
            {err ? <Text style={styles.err} testID="laudo-error">{err}</Text> : null}
            <Text style={styles.note} testID="laudo-disclaimer">{offer.disclaimer}</Text>
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  order: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary },
  doctor: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  b: { fontWeight: "800" },
  note: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  slot: { minHeight: 52, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center", paddingHorizontal: spacing.md },
  slotT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  warnT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 24 },
});
