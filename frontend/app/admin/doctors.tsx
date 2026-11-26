import { useCallback, useEffect, useRef, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { router, useFocusEffect } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Doctor = { doctor_id: string; name: string; crm: string; specialty?: string; clinic?: string; city?: string; email: string; pix_key?: string; pix_key_type?: string; fee: number; active: boolean; crm_check?: { status: string; summary?: string; link?: string; situacao?: string; especialidades_cfm?: string } };
const SPECIALTIES = ["Clínica Médica", "Medicina do Trabalho", "Medicina Legal e Perícia Médica", "Ortopedia e Traumatologia", "Neurologia", "Psiquiatria", "Cardiologia", "Reumatologia",
  "Oftalmologia", "Otorrinolaringologia", "Oncologia Clínica", "Pneumologia", "Endocrinologia e Metabologia", "Nefrologia", "Medicina Física e Reabilitação", "Geriatria",
  "Medicina de Família e Comunidade", "Pediatria", "Ginecologia e Obstetrícia", "Infectologia", "Neurocirurgia", "Cirurgia Geral"];
const CRM_ST: Record<string, { label: string; color: string }> = {
  confirmado: { label: "CRM conferido no CFM pela IA", color: colors.success }, confirmado_equipe: { label: "CRM confirmado pela equipe", color: colors.success },
  divergente: { label: "Atenção: dados diferentes no CFM", color: colors.error }, manual: { label: "Conferir CRM manualmente", color: colors.warning },
};
type Order = { deadline_at?: string | null; overdue?: boolean; order_id: string; client_name?: string; doctor_name: string; status: string; scheduled_at?: string | null; doctor_fee: number; price: number };
const STATUS: Record<string, string> = { aguardando_pagamento: "Aguardando pagamento", pago: "Pago — sem data", agendado: "Agendada", laudo_enviado: "Laudo enviado — pagar médico", medico_pago: "Médico pago", reembolsado: "Cancelada — dinheiro devolvido", expirado: "Expirada (não paga)" };
const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
const FIELDS: [string, string][] = [["name", "Nome do médico"], ["crm", "CRM (ex.: 12345/SP)"], ["specialty", "Especialidades (toque para escolher ou escreva outra)"], ["clinic", "Consultório / clínica"], ["address", "Endereço"], ["city", "Cidade"], ["phone", "Telefone"], ["email", "E-mail de acesso"], ["password", "Senha de acesso (mín. 6)"], ["pix_key", "Chave PIX do médico"], ["pix_key_type", "Tipo da chave (CPF, CNPJ, EMAIL, PHONE, EVP)"], ["fee", "Repasse ao médico por consulta (R$) — o cliente paga R$ 250,00"]];

/** Painel: cadastro de médicos e consultórios, calendário das consultas e pagamento ao médico (PIX Asaas). */
export default function AdminDoctors() {
  const insets = useSafeAreaInsets();
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [form, setForm] = useState<Record<string, string>>({ pix_key_type: "CPF", fee: "100" });
  const [editId, setEditId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [rowBusy, setRowBusy] = useState<string | null>(null);
  const scrollRef = useRef<any>(null);
  useEffect(() => { if (msg) scrollRef.current?.scrollTo?.({ y: 0, animated: true }); }, [msg]);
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
  const verifyCrm = async (d: Doctor) => {
    setMsg("Consultando o CRM no CFM...");
    try { const r = await api<any>(`/admin/doctors/${d.doctor_id}/verify-crm`, { method: "POST" }); setMsg((CRM_ST[r.status] || CRM_ST.manual).label + (r.summary ? `: ${r.summary}` : "")); load(); }
    catch { setMsg("Não foi possível consultar agora."); }
  };
  const confirmCrm = async (d: Doctor) => {
    try { await api(`/admin/doctors/${d.doctor_id}/crm-confirm`, { method: "POST" }); setMsg("Médico confirmado pela equipe."); load(); } catch { setMsg("Não foi possível confirmar."); }
  };
  const pay = async (o: Order) => {
    setMsg(null);
    try { await api(`/admin/laudo-orders/${o.order_id}/pay-doctor`, { method: "POST" }); setMsg("PIX enviado ao médico."); load(); }
    catch (e: any) { setMsg(String(e.message).includes("medico_sem_pix") ? "O médico não tem chave PIX cadastrada." : "Não foi possível fazer o PIX pelo Asaas. Confira o saldo e a chave."); }
  };
  const setFee = async (o: Order, v: string) => {
    setMsg(null);
    try { await api(`/admin/laudo-orders/${o.order_id}/fee`, { method: "PATCH", body: JSON.stringify({ doctor_fee: Number(v.replace(",", ".")) }) }); setMsg("Repasse ao médico atualizado."); load(); }
    catch (e: any) { setMsg(String(e.message).includes("repasse_maior") ? "O repasse não pode ser maior que o valor pago pelo cliente." : "Não foi possível mudar o repasse."); }
  };
  const [confirm, setConfirm] = useState<string | null>(null);
  const cancel = async (o: Order, refund: boolean) => {
    const key = `${o.order_id}-${refund}`;
    if (confirm !== key) { setConfirm(key); return; }
    setConfirm(null); setMsg(null); setRowBusy(key);
    try { await api(`/admin/laudo-orders/${o.order_id}/cancel`, { method: "POST", body: JSON.stringify({ refund }) }); setMsg(refund ? "Consulta cancelada e dinheiro devolvido ao cliente." : "Consulta cancelada. O cliente vai escolher outro horário."); load(); }
    catch { setMsg("Não foi possível cancelar. Tente de novo."); } finally { setRowBusy(null); }
  };
  const reassign = async (o: Order, d: Doctor) => {
    setRowBusy(o.order_id);
    try { const r = await api<any>(`/admin/laudo-orders/${o.order_id}/reassign`, { method: "POST", body: JSON.stringify({ doctor_id: d.doctor_id }) }); setMsg(`Atendimento passado para ${r.doctor_name}. Novo prazo de 2 dias úteis.`); load(); }
    catch (e: any) {
      const m = String(e?.message || "");
      setMsg(m.includes("status_invalido") ? "Só dá para passar atendimentos pagos ou agendados." : m.includes("medico_indisponivel") ? "Esse médico está inativo." : "Não foi possível passar o atendimento. Tente de novo.");
    } finally { setRowBusy(null); }
  };
  const rowProps = { onPay: pay, onFee: setFee, onCancel: cancel, confirm, rowBusy, doctors, onReassign: reassign };
  const CLOSED = ["reembolsado", "expirado"];
  const days = orders.filter((o) => o.scheduled_at && !CLOSED.includes(o.status)).sort((a, b) => a.scheduled_at!.localeCompare(b.scheduled_at!)).reduce<Record<string, Order[]>>((acc, o) => {
    const k = new Date(o.scheduled_at!).toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit", timeZone: "America/Sao_Paulo" });
    (acc[k] = acc[k] || []).push(o); return acc;
  }, {});

  return (
    <View style={styles.root}>
      <ScreenHeader title="Médicos e laudos" />
      <KeyboardAwareScrollView ref={scrollRef} bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="admin-doctors">
        {msg ? <Text style={styles.msg} testID="admin-doctors-msg">{msg}</Text> : null}
        <Text style={styles.h}>Calendário das consultas</Text>
        {Object.keys(days).length === 0 ? <Text style={styles.t}>Nenhuma consulta agendada.</Text> : Object.entries(days).map(([d, list]) => (
          <View key={d} style={{ gap: spacing.sm }}>
            <Text style={styles.day}>{d}</Text>
            {list.map((o) => <OrderRow key={o.order_id} o={o} {...rowProps} />)}
          </View>
        ))}
        {orders.filter((o) => !o.scheduled_at || CLOSED.includes(o.status)).length ? <Text style={styles.h}>Sem data ou encerradas</Text> : null}
        {orders.filter((o) => !o.scheduled_at || CLOSED.includes(o.status)).map((o) => <OrderRow key={o.order_id} o={o} {...rowProps} />)}

        <Text style={styles.h}>Médicos cadastrados ({doctors.length})</Text>
        {doctors.map((d) => (
          <Pressable key={d.doctor_id} style={styles.card} testID={`admin-doctor-${d.doctor_id}`} onPress={() => { setEditId(d.doctor_id); setForm({ ...Object.fromEntries(Object.entries(d).map(([k, v]) => [k, String(v ?? "")])), password: "" }); }}>
            <Text style={styles.b}>{d.name} — CRM {d.crm}</Text>
            {d.crm_check ? (
              <View style={{ gap: 4 }} testID={`doctor-crm-check-${d.doctor_id}`}>
                <Text style={[styles.t, { fontWeight: "800", color: (CRM_ST[d.crm_check.status] || CRM_ST.manual).color }]}>{(CRM_ST[d.crm_check.status] || CRM_ST.manual).label}</Text>
                {d.crm_check.summary ? <Text style={styles.t}>{d.crm_check.summary}</Text> : null}
              </View>
            ) : null}
            <View style={{ gap: 8 }}>
              <PrimaryButton testID={`doctor-verify-crm-${d.doctor_id}`} title="Consultar CRM (IA)" variant="outline" onPress={() => verifyCrm(d)} />
              {d.crm_check && !["confirmado", "confirmado_equipe"].includes(d.crm_check.status) ? (<>
                <PrimaryButton testID={`doctor-crm-open-${d.doctor_id}`} title="Abrir busca do CFM" variant="outline" onPress={() => Linking.openURL(d.crm_check?.link || "https://portal.cfm.org.br/busca-medicos/")} />
                <PrimaryButton testID={`doctor-crm-confirm-${d.doctor_id}`} title="Conferi: confirmar médico" variant="secondary" onPress={() => confirmCrm(d)} />
              </>) : null}
            </View>
            <Text style={styles.t}>{[d.specialty, d.clinic, d.city].filter(Boolean).join(" • ")}{"\n"}Repasse: R$ {Number(d.fee).toFixed(2)} • PIX: {d.pix_key || "não cadastrado"}</Text>
          </Pressable>
        ))}
        <Text style={styles.h}>{editId ? "Editar médico" : "Cadastrar médico ou consultório"}</Text>
        {FIELDS.filter(([k]) => !(editId && k === "email")).map(([k, label]) => (
          <View key={k} style={{ gap: 4 }}>
          <Text style={styles.label}>{label}</Text>
          {k === "specialty" ? (
            <View style={styles.chips} testID="doctor-specialty-picker">
              {SPECIALTIES.map((sp) => {
                const cur = (form.specialty || "").split(",").map((x: string) => x.trim()).filter(Boolean);
                const on = cur.includes(sp);
                return (
                  <Pressable key={sp} testID={`doctor-spec-${sp}`} onPress={() => setForm((f) => ({ ...f, specialty: (on ? cur.filter((x: string) => x !== sp) : [...cur, sp]).join(", ") }))}
                    style={[styles.chip, on && styles.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
                    <Text style={[styles.chipT, on && { color: colors.onBrandPrimary }]}>{sp}</Text>
                  </Pressable>
                );
              })}
            </View>
          ) : null}
          <TextInput testID={`doctor-field-${k}`} style={styles.input} placeholder={label} placeholderTextColor={colors.muted} value={form[k] || ""} onChangeText={(v) => setForm((f) => ({ ...f, [k]: v }))}
            secureTextEntry={k === "password"} autoCapitalize={["email", "password", "pix_key"].includes(k) ? "none" : "sentences"} keyboardType={k === "fee" ? "decimal-pad" : k === "email" ? "email-address" : "default"} />
          </View>
        ))}
        {editId ? <PrimaryButton testID="doctor-toggle-active" title={form.active === "false" ? "Médico inativo — tocar para ativar" : "Médico ativo — tocar para desativar"} variant="outline"
          onPress={() => setForm((f) => ({ ...f, active: f.active === "false" ? "true" : "false" }))} /> : null}
        <PrimaryButton testID="doctor-save" title={editId ? "Salvar alterações" : "Cadastrar médico"} loading={busy} onPress={save} />
        {editId ? <PrimaryButton testID="doctor-cancel" title="Cancelar edição" variant="outline" onPress={() => { setEditId(null); setForm({ pix_key_type: "CPF", fee: "100" }); }} /> : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

function OrderRow({ o, onPay, onFee, onCancel, confirm, rowBusy, doctors, onReassign }: { o: Order; onPay: (o: Order) => void; onFee: (o: Order, v: string) => void; onCancel: (o: Order, refund: boolean) => void; confirm: string | null; rowBusy: string | null; doctors: Doctor[]; onReassign: (o: Order, d: Doctor) => void }) {
  const [fee, setFee] = useState(String(o.doctor_fee ?? 0));
  const [pick, setPick] = useState(false);
  const [sure, setSure] = useState<string | null>(null);
  useEffect(() => { setFee(String(o.doctor_fee ?? 0)); setPick(false); setSure(null); }, [o.doctor_fee, o.doctor_id]);
  const others = doctors.filter((d) => d.active && d.doctor_id !== o.doctor_id);
  const open = !["medico_pago", "reembolsado", "expirado"].includes(o.status);
  const closed = ["reembolsado", "expirado"].includes(o.status);
  return (
    <View style={styles.card} testID={`admin-laudo-${o.order_id}`}>
      <Text style={styles.b}>{o.scheduled_at ? new Date(o.scheduled_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" }) + " — " : ""}{o.client_name || "Cliente"} com {o.doctor_name}</Text>
      <Text style={styles.t}>{STATUS[o.status] || o.status}</Text>
      {o.deadline_at ? <Text style={[styles.t, { fontWeight: "800", color: o.overdue ? colors.error : colors.onSurface }]} testID={`admin-laudo-deadline-${o.order_id}`}>{o.overdue ? "⚠ Prazo vencido em " : "Prazo: "}{new Date(o.deadline_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}</Text> : null}
      {["pago", "agendado"].includes(o.status) && others.length ? (
        <View style={{ gap: 8 }}>
          <PrimaryButton testID={`admin-reassign-${o.order_id}`} title={pick ? "Fechar" : "Passar para outro médico"} variant={o.overdue ? "primary" : "outline"} onPress={() => setPick(!pick)} />
          {pick ? others.map((d) => (
            <PrimaryButton key={d.doctor_id} testID={`admin-reassign-${o.order_id}-${d.doctor_id}`} title={sure === d.doctor_id ? `Confirmar: passar para ${d.name}` : `${d.name} — CRM ${d.crm}`} variant={sure === d.doctor_id ? "primary" : "secondary"} loading={rowBusy === o.order_id}
              onPress={() => (sure === d.doctor_id ? onReassign(o, d) : setSure(d.doctor_id))} />
          )) : null}
        </View>
      ) : null}
      {!closed ? <Text style={styles.t} testID={`admin-laudo-split-${o.order_id}`}>Cliente paga {brl(o.price)} • Repasse ao médico {brl(o.doctor_fee)} • Fica com o app {brl((o.price || 0) - (o.doctor_fee || 0))}</Text> : null}
      {open ? (
        <View style={styles.feeRow}>
          <Text style={[styles.t, { width: "100%" }]}>Repasse ao médico desta consulta (R$):</Text>
          <TextInput testID={`admin-laudo-fee-${o.order_id}`} style={[styles.input, { flex: 1 }]} value={fee} onChangeText={setFee} keyboardType="decimal-pad" placeholder="Repasse (R$)" placeholderTextColor={colors.muted} />
          <PrimaryButton testID={`admin-laudo-fee-save-${o.order_id}`} title="Salvar repasse" variant="outline" onPress={() => onFee(o, fee)} />
        </View>
      ) : null}
      {!["aguardando_pagamento", "expirado"].includes(o.status) ? <PrimaryButton testID={`admin-med-chat-${o.order_id}`} title="Ver conversa do atendimento" variant="outline" onPress={() => router.push(`/admin/med-chat/${o.order_id}` as any)} /> : null}
      {o.status === "laudo_enviado" ? <PrimaryButton testID={`admin-pay-doctor-${o.order_id}`} title="Pagar médico (PIX automático)" onPress={() => onPay(o)} /> : null}
      {o.status === "agendado" ? <PrimaryButton testID={`admin-laudo-cancel-${o.order_id}`} title={confirm === `${o.order_id}-false` ? "Toque de novo para confirmar" : "Cancelar (cliente escolhe outro horário)"} variant="outline" loading={rowBusy === `${o.order_id}-false`} onPress={() => onCancel(o, false)} /> : null}
      {["agendado", "pago"].includes(o.status) ? <PrimaryButton testID={`admin-laudo-refund-${o.order_id}`} title={confirm === `${o.order_id}-true` ? "Toque de novo para confirmar a devolução" : "Cancelar e devolver o dinheiro"} variant="outline" loading={rowBusy === `${o.order_id}-true`} onPress={() => onCancel(o, true)} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { minHeight: 44, paddingHorizontal: 12, borderRadius: 22, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  day: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, textTransform: "capitalize" },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  msg: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  feeRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", flexWrap: "wrap" },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
});
