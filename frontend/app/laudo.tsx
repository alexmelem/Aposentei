import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { track } from "@/src/utils/analytics";

type Doctor = { doctor_id: string; name: string; crm: string; specialty?: string; clinic?: string; city?: string; price?: number; options?: Opt[] };
type Order = { order_id: string; doctor_name: string; status: string; invoice_url?: string; scheduled_at?: string | null; meet_url?: string | null; google_event_id?: string | null; can_change?: boolean; change_deadline?: string; refund_allowed?: boolean; exam_requests?: { request_id: string; text: string }[] };
type Opt = { n: number; total: number; installment: number; interest: number };
const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
type Offer = { doctors: Doctor[]; price: number; options?: Opt[]; partners: { name: string; url: string }[]; disclaimer: string; partner_disclaimer: string; doctor_disclaimer: string; has_laudo: boolean; orders: Order[] };
type Slot = { start: string; label: string };

const STATUS: Record<string, string> = {
  aguardando_pagamento: "Aguardando o pagamento (cancela sozinho em 3 dias se não for pago)", pago: "Pago — converse com o médico pelo chat ou escolha um horário", agendado: "Consulta agendada",
  laudo_enviado: "Laudo enviado", laudo_assinando: "O médico está assinando o seu laudo", medico_pago: "Concluído", reembolsado: "Cancelada — valor devolvido",
};

/** Laudo médico: enviar o laudo, ou conseguir um (médico cadastrado por R$ 250,00 em até 5x, ou parceiros indicados). */
export default function LaudoScreen({ inTab = false }: { inTab?: boolean }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [offer, setOffer] = useState<Offer | null>(null);
  const [slots, setSlots] = useState<Slot[]>([]);
  const scrollRef = useRef<ScrollView>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [mode, setMode] = useState<null | "change" | "cancel" | "refund">(null);
  const [info, setInfo] = useState<string | null>(null);
  const [aware, setAware] = useState<string | null>(null);
  const [nInst, setNInst] = useState(1);

  const load = useCallback(async () => {
    try {
      const o = await api<Offer>("/laudo/offer");
      setOffer(o);
      const paid = o.orders.find((x) => x.status === "pago" || (x.status === "agendado" && x.can_change));
      if (paid) setSlots((await api<any[]>(`/laudo/orders/${paid.order_id}/slots`).catch(() => [])).flatMap((d: any) => (d.slots || []).map((s: any) => ({ start: s.start, label: `${d.label} — ${s.label}` }))));
    } catch { setErr("Não foi possível carregar. Tente de novo."); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { if (info || err) scrollRef.current?.scrollTo({ y: 0, animated: true }); }, [info, err]);

  const buy = async (doctor_id: string) => {
    setBusy(true); setErr(null);
    try {
      const o = await api<Order>("/laudo/orders", { method: "POST", body: JSON.stringify({ doctor_id, installments: nInst }) });
      track("buy_medical_consult", {});
      if (o.invoice_url) Linking.openURL(o.invoice_url);
      await load();
    } catch (e: any) {
      const m = String(e.message);
      setErr(m.includes("cpf_obrigatorio") ? "Cadastre o seu CPF em Perfil antes de contratar." : m.includes("pedido_em_aberto") ? "Você já tem um pedido de laudo em andamento." : "Não foi possível criar o pagamento. Tente de novo.");
    } finally { setBusy(false); }
  };
  const schedule = async (order_id: string, slot: Slot) => {
    setBusy(true); setErr(null); setInfo(null);
    try { await api(`/laudo/orders/${order_id}/schedule`, { method: "POST", body: JSON.stringify({ slot_start: slot.start }) }); setMode(null); setInfo(`Consulta marcada para ${slot.label}.`); await load(); }
    catch (e: any) { setErr(String(e.message).includes("prazo_encerrado") ? "O prazo para trocar o horário já passou (até 2 dias úteis antes da consulta)." : "Esse horário não está disponível. Escolha outro."); } finally { setBusy(false); }
  };
  const cancel = async (order_id: string, refund: boolean) => {
    setBusy(true); setErr(null); setInfo(null);
    try {
      await api(`/laudo/orders/${order_id}/cancel`, { method: "POST", body: JSON.stringify({ refund }) });
      setMode(null);
      setInfo(refund ? "Consulta cancelada. O valor será devolvido pelo mesmo meio de pagamento." : "Consulta cancelada. Escolha abaixo o novo horário.");
      await load();
    } catch (e: any) { setErr(String(e.message).includes("prazo_encerrado") ? "O prazo para cancelar já passou (até 2 dias úteis antes da consulta)." : "Não foi possível cancelar. Tente de novo."); } finally { setBusy(false); }
  };

  const slotList = (order_id: string) => [
    <Text key="note" style={styles.note} testID="laudo-slot-note">Atenção: se você escolher um horário a menos de 2 dias úteis, não será possível trocar nem cancelar com devolução do valor.</Text>,
    ...slots.slice(0, 16).map((s) => (
      <Pressable key={s.start} testID={`laudo-slot-${s.start}`} disabled={busy} onPress={() => schedule(order_id, s)} style={styles.slot}><Text style={styles.slotT}>{s.label}</Text></Pressable>
    )),
  ];

  const open = offer?.orders.find((o) => ["aguardando_pagamento", "pago", "agendado", "laudo_assinando"].includes(o.status));
  return (
    <View style={styles.root}>
      <ScreenHeader title={inTab ? "Consulta médica" : "Laudo médico"} noBack={inTab} />
      <ScrollView ref={scrollRef} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="laudo-screen">
        {!offer ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : (
          <>
            {info ? <Text style={styles.ok} testID="laudo-info">{info}</Text> : null}
            {err ? <Text style={styles.err} testID="laudo-error">{err}</Text> : null}
            {offer.doctors.length ? <View style={styles.tutorial} testID="laudo-tutorial">
              <Text style={styles.h2}>Como funciona o laudo médico pelo app</Text>
              {["Escolha o médico e pague a consulta (R$ 250,00, à vista ou no cartão em até 5x).", "O chat com o médico abre na hora. A consulta é por texto ou áudio, sem vídeo.",
                "Conte o que sente e mande fotos, exames, laudos e receitas que você já tem.", "O médico responde em até 2 dias úteis e pode pedir mais exames.",
                "Ele emite o laudo assinado com certificado digital. O laudo chega em Meus documentos e vai para o seu pedido no INSS."].map((t, i) => (
                <View key={i} style={styles.step}>
                  <View style={styles.stepN}><Text style={styles.stepNT}>{i + 1}</Text></View>
                  <Text style={[styles.t, { flex: 1 }]}>{t}</Text>
                </View>
              ))}
              <Text style={styles.note} testID="laudo-purpose-note">Importante: a consulta serve só para emitir o laudo para o INSS. Não é acompanhamento médico: não há tratamento, remédios nem receitas.</Text>
            </View> : null}
            <View style={styles.box}>
              <MaterialCommunityIcons name="file-document-edit" size={40} color={colors.brandPrimary} />
              <Text style={styles.h}>Envie o seu laudo médico</Text>
              <Text style={styles.t}>Para analisar a doença, o acidente ou a deficiência, precisamos do laudo médico (com CID), exames e receitas.</Text>
              <PrimaryButton testID="laudo-send" title="Já tenho: enviar o laudo" onPress={() => router.push({ pathname: "/documents", params: { kind: "laudo" } })}
                icon={<MaterialCommunityIcons name="upload" size={26} color={colors.onBrandPrimary} />} />
            </View>

            {!open && offer.orders.find((o) => ["laudo_enviado", "medico_pago"].includes(o.status)) ? (
              <PrimaryButton testID="laudo-chat-history" title="Ver a conversa com o médico" variant="outline"
                onPress={() => router.push(`/consulta/${offer.orders.find((o) => ["laudo_enviado", "medico_pago"].includes(o.status))!.order_id}` as any)} />
            ) : null}
            {open ? (
              <View style={styles.order} testID="laudo-order">
                <Text style={styles.h2}>Sua consulta médica — {open.doctor_name}</Text>
                <Text style={styles.t} testID="laudo-order-status">{STATUS[open.status] || open.status}{open.scheduled_at ? `: ${new Date(open.scheduled_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}` : ""}</Text>
                {["pago", "agendado", "laudo_assinando"].includes(open.status) ? (
                  <View style={styles.chatCard} testID="laudo-chat-card">
                    <MaterialCommunityIcons name="chat-processing" size={44} color={colors.onBrandPrimary} />
                    <Text style={styles.chatH}>Sua consulta é pelo chat</Text>
                    <Text style={styles.chatT}>Converse com o médico por texto ou áudio (sem vídeo). Mande também fotos e exames. O médico responde em até 2 dias úteis.</Text>
                    <Pressable testID="laudo-chat" onPress={() => router.push(`/consulta/${open.order_id}` as any)} style={styles.chatBtn} accessibilityRole="button">
                      <Text style={styles.chatBtnT}>Abrir o chat com o médico</Text>
                    </Pressable>
                  </View>
                ) : null}
                {open.status === "agendado" && open.google_event_id ? <Text style={styles.t} testID="laudo-invite-note">Você vai receber o convite da consulta no seu e-mail (Google Agenda).</Text> : null}
                {(open.exam_requests || []).length ? (
                  <View style={styles.examReq} testID="laudo-exam-requests">
                    <Text style={styles.h2}>O médico pediu estes exames</Text>
                    {open.exam_requests!.map((r) => <Text key={r.request_id} style={styles.t} testID={`laudo-exam-request-${r.request_id}`}>• {r.text}</Text>)}
                    <PrimaryButton testID="laudo-exam-send" title="Enviar exames pelo chat" variant="secondary" onPress={() => router.push(`/consulta/${open.order_id}` as any)} />
                  </View>
                ) : null}
                {open.status === "aguardando_pagamento" && open.invoice_url ? <PrimaryButton testID="laudo-pay" title={`Pagar ${brl((open as any).total_charged || open.price || 250)}`} onPress={() => Linking.openURL(open.invoice_url!)} /> : null}
                {open.status === "pago" && !slots.length ? <Text style={styles.t} testID="laudo-no-slots">O médico ainda não abriu horários. Nossa equipe vai avisar você assim que houver datas.</Text> : null}
                {open.status === "pago" && slots.length ? slotList(open.order_id) : null}
                {open.status === "pago" && open.refund_allowed ? (mode === "refund" ? (
                  <>
                    <Text style={styles.h2}>Tem certeza? O pedido será encerrado e o valor devolvido.</Text>
                    <PrimaryButton testID="laudo-refund-confirm" title="Sim, devolver o dinheiro" variant="secondary" loading={busy} onPress={() => cancel(open.order_id, true)} />
                    <PrimaryButton testID="laudo-refund-back" title="Voltar" variant="outline" onPress={() => setMode(null)} />
                  </>
                ) : <PrimaryButton testID="laudo-refund-paid" title="Não quero mais: pedir o dinheiro de volta" variant="outline" onPress={() => setMode("refund")} />) : null}
                {open.status === "agendado" && open.can_change ? (
                  <>
                    <Text style={styles.note} testID="laudo-change-deadline">Você pode trocar o horário ou cancelar até {open.change_deadline} (2 dias úteis antes da consulta). Depois disso não há troca nem devolução do valor.</Text>
                    {mode === null ? (
                      <>
                        <PrimaryButton testID="laudo-change" title="Trocar o horário" variant="secondary" onPress={() => setMode("change")} />
                        <PrimaryButton testID="laudo-cancel" title="Cancelar a consulta" variant="outline" onPress={() => setMode("cancel")} />
                      </>
                    ) : mode === "change" ? (
                      <>
                        <Text style={styles.h2}>Escolha o novo horário</Text>
                        {slots.length ? slotList(open.order_id) : <Text style={styles.t}>Não há outros horários livres agora.</Text>}
                        <PrimaryButton testID="laudo-change-back" title="Voltar" variant="outline" onPress={() => setMode(null)} />
                      </>
                    ) : (
                      <>
                        <Text style={styles.h2}>Como você prefere?</Text>
                        <PrimaryButton testID="laudo-cancel-rebook" title="Cancelar e marcar outro dia" variant="secondary" loading={busy} onPress={() => cancel(open.order_id, false)} />
                        <PrimaryButton testID="laudo-cancel-refund" title="Cancelar e pedir o dinheiro de volta" variant="outline" loading={busy} onPress={() => cancel(open.order_id, true)} />
                        <PrimaryButton testID="laudo-cancel-back" title="Voltar, manter a consulta" variant="outline" onPress={() => setMode(null)} />
                      </>
                    )}
                  </>
                ) : null}
                {open.status === "agendado" && !open.can_change ? <Text style={styles.note} testID="laudo-change-closed">O prazo para trocar ou cancelar terminou em {open.change_deadline}. Se a consulta não for realizada por sua ausência, não há devolução do valor. Em caso de urgência, fale com a nossa equipe.</Text> : null}
              </View>
            ) : null}

            <Text style={styles.h2}>Não tem laudo?</Text>
            {offer.doctors.length ? (
              <>
                <Text style={styles.t}>Faça uma consulta médica com um profissional parceiro e, se o médico avaliar que é o caso, receba o laudo aqui no app. Valor: definido por cada médico (a partir de <Text style={styles.b}>{brl(offer?.price || 250)}</Text>), pago pelo app direto ao médico, à vista (PIX ou cartão) ou no cartão em até 5x, com a taxa do parcelamento por sua conta, cobrada pelo Asaas. Depois do pagamento, você escolhe a data da consulta. Troca de horário e cancelamento com devolução do valor só até 2 dias úteis antes da consulta; depois de realizada a consulta, não há devolução.</Text>
                <View style={styles.warn} testID="laudo-doctor-disclaimer"><MaterialCommunityIcons name="alert-circle" size={26} color={colors.warning} /><Text style={styles.warnT}>{offer.doctor_disclaimer}</Text></View>
                {offer.doctors.map((d) => (
                  <View key={d.doctor_id} style={styles.doctor} testID={`laudo-doctor-${d.doctor_id}`}>
                    <Text style={styles.h2}>{d.name} <Text style={styles.note}>(profissional parceiro)</Text></Text>
                    <Text style={styles.b} testID={`laudo-price-${d.doctor_id}`}>Consulta: {brl(d.price || offer.price)}</Text>
                    <Text style={styles.t}>CRM {d.crm}{d.specialty ? ` • ${d.specialty}` : ""}{d.clinic ? `\n${d.clinic}` : ""}{d.city ? ` — ${d.city}` : ""}</Text>
                    {!open ? (<>
                      <Pressable testID={`laudo-aware-${d.doctor_id}`} onPress={() => setAware(aware === d.doctor_id ? null : d.doctor_id)} style={styles.awareRow} accessibilityRole="checkbox" accessibilityState={{ checked: aware === d.doctor_id }}>
                        <MaterialCommunityIcons name={aware === d.doctor_id ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
                        <Text style={[styles.t, { flex: 1 }]}>Estou ciente de que a consulta é só para o laudo do INSS, sem tratamento nem receitas.</Text>
                      </Pressable>
                      {aware === d.doctor_id && (d.options || offer?.options)?.length ? (
                        <View style={styles.opts} testID={`laudo-opts-${d.doctor_id}`}>
                          <Text style={styles.note}>Como você quer pagar?</Text>
                          {(d.options || offer.options || []).map((o) => (
                            <Pressable key={o.n} testID={`laudo-opt-${o.n}`} onPress={() => setNInst(o.n)} style={[styles.opt, nInst === o.n && styles.optOn]} accessibilityRole="radio" accessibilityState={{ checked: nInst === o.n }}>
                              <MaterialCommunityIcons name={nInst === o.n ? "radiobox-marked" : "radiobox-blank"} size={22} color={colors.brandPrimary} />
                              <Text style={[styles.t, { flex: 1 }]}>{o.n === 1 ? `À vista (PIX ou cartão) — ${brl(o.total)}` : `${o.n}x de ${brl(o.installment)} no cartão — total ${brl(o.total)}`}</Text>
                            </Pressable>
                          ))}
                        </View>
                      ) : null}
                      <PrimaryButton testID={`laudo-buy-${d.doctor_id}`} title={nInst > 1 ? `Contratar em ${nInst}x` : `Contratar — ${brl(d.price || offer?.price || 250)}`} loading={busy} disabled={aware !== d.doctor_id} onPress={() => buy(d.doctor_id)} />
                    </>) : null}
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
            <Text style={styles.note} testID="laudo-disclaimer">{offer.disclaimer}</Text>
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  opts: { gap: spacing.xs },
  opt: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  optOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  tutorial: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary },
  step: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  stepN: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  stepNT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  awareRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  chatCard: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary, alignItems: "center" },
  chatH: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  chatT: { fontSize: fontSize.base, color: colors.onBrandPrimary, textAlign: "center", lineHeight: 26 },
  chatBtn: { alignSelf: "stretch", minHeight: 60, borderRadius: radius.md, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center" },
  chatBtnT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary, textAlign: "center", paddingHorizontal: spacing.sm },
  root: { flex: 1, backgroundColor: colors.surface },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  order: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary },
  examReq: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surfaceSecondary },
  doctor: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  b: { fontWeight: "800" },
  note: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  ok: { color: colors.success, fontSize: fontSize.base, fontWeight: "700" },
  slot: { minHeight: 52, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center", paddingHorizontal: spacing.md },
  slotT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  warnT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 24 },
});
