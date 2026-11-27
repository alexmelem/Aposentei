import { useCallback, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import * as Clipboard from "expo-clipboard";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

type S = { session_id: string; client_name: string; slot_start: string; value: number; billing: "PIX" | "BOLETO"; status: string; invoice_url?: string; pix_payload?: string | null; link_sessao_privada?: string | null; uc: { uc_liquido: number } };
const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const ST: Record<string, string> = { aguardando_pagamento: "Aguardando pagamento", pago: "Pago — link liberado", cancelado: "Cancelado" };

function toIso(date: string, time: string): string | null {
  const d = date.match(/^(\d{2})\/(\d{2})\/(\d{4})$/), t = time.match(/^(\d{2}):(\d{2})$/);
  if (!d || !t) return null;
  const dt = new Date(Number(d[3]), Number(d[2]) - 1, Number(d[1]), Number(t[1]), Number(t[2]));
  return isNaN(dt.getTime()) ? null : dt.toISOString();
}

/** Agenda privada do profissional: agenda a chamada (inclusive de clientes de fora), o app emite boleto/PIX e libera o link único após o pagamento. */
export function ProSessions() {
  const [rows, setRows] = useState<S[] | null>(null);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", cpf: "", email: "", phone: "", date: "", time: "", value: "", billing: "PIX" as "PIX" | "BOLETO" });
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [pending, setPending] = useState(false);
  const load = useCallback(() => { api<any>("/pro/status").then((r) => setPending(!!(r.em_analise || r.recusado))).catch(() => {}); api<S[]>("/pro/sessions").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(load);
  const set = (k: keyof typeof f) => (v: string) => setF((o) => ({ ...o, [k]: v }));
  const create = async () => {
    const iso = toIso(f.date.trim(), f.time.trim());
    if (f.name.trim().length < 3 || f.cpf.replace(/\D/g, "").length < 11 || !f.email.includes("@") || f.phone.replace(/\D/g, "").length < 10) return setMsg({ ok: false, t: "Preencha nome, CPF, e-mail e celular do cliente." });
    if (!iso) return setMsg({ ok: false, t: "Data no formato DD/MM/AAAA e hora no formato HH:MM." });
    setBusy("new"); setMsg(null);
    try {
      const v = Number(f.value.replace(",", "."));
      await api("/pro/sessions", { method: "POST", body: JSON.stringify({ client_name: f.name.trim(), cpf: f.cpf, email: f.email.trim(), phone: f.phone, slot_start: iso, billing: f.billing, ...(v ? { value: v } : {}) }) });
      setMsg({ ok: true, t: "Cobrança enviada ao e-mail do cliente. O link da chamada é liberado quando o pagamento for identificado." });
      setF({ name: "", cpf: "", email: "", phone: "", date: "", time: "", value: "", billing: "PIX" }); setOpen(false); load();
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m.includes("abaixo_do_piso") ? "O valor está abaixo do piso mínimo." : m.includes("horario_passado") ? "Escolha uma data futura." : m.includes("em_analise") ? "Seu cadastro ainda está em análise." : "Não foi possível emitir a cobrança." });
    } finally { setBusy(null); }
  };
  const cancel = async (id: string) => { setBusy(id); try { await api(`/pro/sessions/${id}/cancel`, { method: "POST" }); load(); } catch {} finally { setBusy(null); } };

  return (
    <View style={styles.wrap} testID="pro-sessions">
      <Text style={styles.h}>Minha agenda de chamadas</Text>
      <Text style={styles.small}>Agende chamadas de vídeo com qualquer cliente, inclusive de fora do app. O cliente paga antes, por PIX ou boleto. O custo de uso do sistema já é abatido no pagamento e o restante fica com você.</Text>
      {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="pro-sessions-msg">{msg.t}</Text> : null}
      {pending ? <Text style={styles.small} testID="pro-sessions-pending">A agenda fica disponível depois da aprovação do seu cadastro.</Text> : !open ? <PrimaryButton testID="pro-session-new" title="Agendar chamada e cobrar" onPress={() => setOpen(true)} /> : (
        <View style={styles.card}>
          <TextInput testID="ps-name" style={styles.input} value={f.name} onChangeText={set("name")} placeholder="Nome do cliente" placeholderTextColor={colors.muted} />
          <TextInput testID="ps-cpf" style={styles.input} value={f.cpf} onChangeText={set("cpf")} keyboardType="number-pad" placeholder="CPF" placeholderTextColor={colors.muted} />
          <TextInput testID="ps-email" style={styles.input} value={f.email} onChangeText={set("email")} autoCapitalize="none" keyboardType="email-address" placeholder="E-mail" placeholderTextColor={colors.muted} />
          <TextInput testID="ps-phone" style={styles.input} value={f.phone} onChangeText={set("phone")} keyboardType="phone-pad" placeholder="Celular com DDD" placeholderTextColor={colors.muted} />
          <View style={styles.row}>
            <TextInput testID="ps-date" style={[styles.input, { flex: 1 }]} value={f.date} onChangeText={set("date")} placeholder="DD/MM/AAAA" placeholderTextColor={colors.muted} />
            <TextInput testID="ps-time" style={[styles.input, { flex: 1 }]} value={f.time} onChangeText={set("time")} placeholder="HH:MM" placeholderTextColor={colors.muted} />
          </View>
          <TextInput testID="ps-value" style={styles.input} value={f.value} onChangeText={(t) => set("value")(t.replace(/[^\d.,]/g, ""))} keyboardType="decimal-pad" placeholder="Valor (vazio = seu valor da chamada)" placeholderTextColor={colors.muted} />
          <View style={styles.row}>
            {(["PIX", "BOLETO"] as const).map((b) => (
              <Pressable key={b} testID={`ps-billing-${b}`} onPress={() => setF((o) => ({ ...o, billing: b }))} style={[styles.seg, f.billing === b && styles.segOn]} accessibilityRole="radio" accessibilityState={{ selected: f.billing === b }}>
                <Text style={[styles.segT, f.billing === b && { color: colors.onBrandPrimary }]}>{b === "PIX" ? "PIX" : "Boleto"}</Text>
              </Pressable>
            ))}
          </View>
          <PrimaryButton testID="ps-submit" title="Emitir cobrança" loading={busy === "new"} onPress={create} />
          <PrimaryButton testID="ps-close" title="Fechar" variant="outline" onPress={() => setOpen(false)} />
        </View>
      )}
      {(rows || []).map((r) => (
        <View key={r.session_id} style={styles.card} testID={`ps-row-${r.session_id}`}>
          <Text style={styles.b}>{r.client_name} · {new Date(r.slot_start).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</Text>
          <Text style={styles.small}>{brl(r.value)} por {r.billing === "PIX" ? "PIX" : "boleto"} · {ST[r.status] || r.status}</Text>
          <Text style={styles.small}>Custo do sistema: {brl(r.uc?.uc_liquido)} · Você recebe: {brl(r.value - (r.uc?.uc_liquido || 0))}</Text>
          {r.link_sessao_privada ? (
            <View style={styles.row}>
              <View style={{ flex: 1 }}><PrimaryButton testID={`ps-open-${r.session_id}`} title="Entrar na chamada" onPress={() => Linking.openURL(r.link_sessao_privada!)} /></View>
              <View style={{ flex: 1 }}><PrimaryButton testID={`ps-copy-${r.session_id}`} title="Copiar link" variant="outline" onPress={() => Clipboard.setStringAsync(r.link_sessao_privada!)} /></View>
            </View>
          ) : null}
          {r.status === "aguardando_pagamento" ? (
            <View style={styles.row}>
              {r.invoice_url ? <View style={{ flex: 1 }}><PrimaryButton testID={`ps-invoice-${r.session_id}`} title="Ver cobrança" variant="outline" onPress={() => Linking.openURL(r.invoice_url!)} /></View> : null}
              <View style={{ flex: 1 }}><PrimaryButton testID={`ps-cancel-${r.session_id}`} title="Cancelar" variant="outline" loading={busy === r.session_id} onPress={() => cancel(r.session_id)} /></View>
            </View>
          ) : null}
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  row: { flexDirection: "row", gap: spacing.sm },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
