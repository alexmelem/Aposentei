import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Doctor = { doctor_id: string; name: string; crm: string; specialty?: string; clinic?: string; city?: string; email: string; pix_key?: string; pix_key_type?: string; fee: number; active: boolean };
type Order = { order_id: string; client_name?: string; doctor_name: string; status: string; scheduled_at?: string | null; doctor_fee: number; price: number };
const STATUS: Record<string, string> = { aguardando_pagamento: "Aguardando pagamento", pago: "Pago — sem data", agendado: "Agendada", laudo_enviado: "Laudo enviado — pagar médico", medico_pago: "Médico pago" };
const FIELDS: [string, string][] = [["name", "Nome do médico"], ["crm", "CRM (ex.: 12345/SP)"], ["specialty", "Especialidade"], ["clinic", "Consultório / clínica"], ["address", "Endereço"], ["city", "Cidade"], ["phone", "Telefone"], ["email", "E-mail de acesso"], ["password", "Senha de acesso (mín. 6)"], ["pix_key", "Chave PIX do médico"], ["pix_key_type", "Tipo da chave (CPF, CNPJ, EMAIL, PHONE, EVP)"], ["fee", "Valor pago ao médico por laudo (R$)"]];

/** Painel: cadastro de médicos e consultórios, calendário das consultas e pagamento ao médico (PIX Asaas). */
export default function AdminDoctors() {
  const insets = useSafeAreaInsets();
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [form, setForm] = useState<Record<string, string>>({ pix_key_type: "CPF", fee: "100" });
  const [editId, setEditId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    api<Doctor[]>("/admin/doctors").then(setDoctors).catch(() => {});
    api<Order[]>("/admin/laudo-orders").then(setOrders).catch(() => {});
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const body: any = { ...form, fee: Number(String(form.fee || "0").replace(",", ".")), active: form.active !== "false", password: form.password || undefined };
      if (editId) { delete body.email; delete body.doctor_id; delete body.user_id; delete body.created_at; }
      await api(editId ? `/admin/doctors/${editId}` : "/admin/doctors", { method: editId ? "PATCH" : "POST", body: JSON.stringify(body) });
      setForm({ pix_key_type: "CPF", fee: "100" }); setEditId(null); setMsg("Médico salvo."); load();
    } catch (e: any) { setMsg(String(e.message).includes("email_em_uso") ? "Este e-mail já está em uso." : "Confira os campos (nome, CRM, e-mail e senha são obrigatórios)."); } finally { setBusy(false); }
  };
  const pay = async (o: Order) => {
    setMsg(null);
    try { await api(`/admin/laudo-orders/${o.order_id}/pay-doctor`, { method: "POST" }); setMsg("PIX enviado ao médico."); load(); }
    catch (e: any) { setMsg(String(e.message).includes("medico_sem_pix") ? "O médico não tem chave PIX cadastrada." : "Não foi possível fazer o PIX pelo Asaas. Confira o saldo e a chave."); }
  };
  const days = orders.filter((o) => o.scheduled_at).reduce<Record<string, Order[]>>((acc, o) => {
    const k = new Date(o.scheduled_at!).toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" });
    (acc[k] = acc[k] || []).push(o); return acc;
  }, {});

  return (
    <View style={styles.root}>
      <ScreenHeader title="Médicos e laudos" />
      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="admin-doctors">
        {msg ? <Text style={styles.msg} testID="admin-doctors-msg">{msg}</Text> : null}
        <Text style={styles.h}>Calendário das consultas</Text>
        {Object.keys(days).length === 0 ? <Text style={styles.t}>Nenhuma consulta agendada.</Text> : Object.entries(days).map(([d, list]) => (
          <View key={d} style={{ gap: spacing.sm }}>
            <Text style={styles.day}>{d}</Text>
            {list.map((o) => <OrderRow key={o.order_id} o={o} onPay={pay} />)}
          </View>
        ))}
        {orders.filter((o) => !o.scheduled_at).length ? <Text style={styles.h}>Sem data</Text> : null}
        {orders.filter((o) => !o.scheduled_at).map((o) => <OrderRow key={o.order_id} o={o} onPay={pay} />)}

        <Text style={styles.h}>Médicos cadastrados ({doctors.length})</Text>
        {doctors.map((d) => (
          <Pressable key={d.doctor_id} style={styles.card} testID={`admin-doctor-${d.doctor_id}`} onPress={() => { setEditId(d.doctor_id); setForm({ ...Object.fromEntries(Object.entries(d).map(([k, v]) => [k, String(v ?? "")])), password: "" }); }}>
            <Text style={styles.b}>{d.name} — CRM {d.crm}</Text>
            <Text style={styles.t}>{[d.specialty, d.clinic, d.city].filter(Boolean).join(" • ")}{"\n"}Repasse: R$ {Number(d.fee).toFixed(2)} • PIX: {d.pix_key || "não cadastrado"}</Text>
          </Pressable>
        ))}
        <Text style={styles.h}>{editId ? "Editar médico" : "Cadastrar médico ou consultório"}</Text>
        {FIELDS.filter(([k]) => !(editId && k === "email")).map(([k, label]) => (
          <TextInput key={k} testID={`doctor-field-${k}`} style={styles.input} placeholder={label} placeholderTextColor={colors.muted} value={form[k] || ""} onChangeText={(v) => setForm((f) => ({ ...f, [k]: v }))}
            secureTextEntry={k === "password"} autoCapitalize={["email", "password", "pix_key"].includes(k) ? "none" : "sentences"} keyboardType={k === "fee" ? "decimal-pad" : k === "email" ? "email-address" : "default"} />
        ))}
        {editId ? <PrimaryButton testID="doctor-toggle-active" title={form.active === "false" ? "Médico inativo — tocar para ativar" : "Médico ativo — tocar para desativar"} variant="outline"
          onPress={() => setForm((f) => ({ ...f, active: f.active === "false" ? "true" : "false" }))} /> : null}
        <PrimaryButton testID="doctor-save" title={editId ? "Salvar alterações" : "Cadastrar médico"} loading={busy} onPress={save} />
        {editId ? <PrimaryButton testID="doctor-cancel" title="Cancelar edição" variant="outline" onPress={() => { setEditId(null); setForm({ pix_key_type: "CPF", fee: "100" }); }} /> : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

function OrderRow({ o, onPay }: { o: Order; onPay: (o: Order) => void }) {
  return (
    <View style={styles.card} testID={`admin-laudo-${o.order_id}`}>
      <Text style={styles.b}>{o.scheduled_at ? new Date(o.scheduled_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) + " — " : ""}{o.client_name || "Cliente"} com {o.doctor_name}</Text>
      <Text style={styles.t}>{STATUS[o.status] || o.status} • Repasse R$ {Number(o.doctor_fee).toFixed(2)}</Text>
      {o.status === "laudo_enviado" ? <PrimaryButton testID={`admin-pay-doctor-${o.order_id}`} title="Pagar médico (PIX automático)" onPress={() => onPay(o)} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  day: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textTransform: "capitalize" },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  msg: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
});
