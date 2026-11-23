import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import * as DocumentPicker from "expo-document-picker";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { useAuth } from "@/src/utils/auth";
import { DoctorAgenda } from "@/src/components/DoctorAgenda";

type Order = { order_id: string; client_name?: string; status: string; scheduled_at?: string | null; meet_url?: string | null; doctor_fee?: number };
const STATUS: Record<string, string> = { pago: "Paga — aguardando o cliente escolher a data", agendado: "Consulta agendada", laudo_enviado: "Laudo enviado — pagamento liberado", medico_pago: "Pago ao médico", reembolsado: "Cancelada — valor devolvido ao cliente" };

/** Área do médico: consultas agendadas, informar realização e enviar o laudo. */
export default function DoctorScreen() {
  const insets = useSafeAreaInsets();
  const { signOut } = useAuth();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [term, setTerm] = useState<{ text: string; accepted_at?: string | null } | null>(null);
  const [termOk, setTermOk] = useState(false);
  const load = useCallback(async () => { try { setOrders((await api<Order[]>("/doctor/orders")).filter((o) => !["expirado", "aguardando_pagamento"].includes(o.status))); } catch { setErr("Não foi possível carregar."); } }, []);
  useFocusEffect(useCallback(() => { load(); api<any>("/doctor/terms").then(setTerm).catch(() => setErr("Não foi possível carregar o termo de telemedicina. Puxe a tela para baixo para tentar de novo.")); }, [load]));
  const acceptTerm = async () => {
    try { await api("/doctor/terms/accept", { method: "POST" }); setTerm((t) => (t ? { ...t, accepted_at: new Date().toISOString() } : t)); }
    catch { setErr("Não foi possível registrar o aceite. Tente de novo."); }
  };

  const cancel = async (o: Order) => {
    if (confirmId !== o.order_id) { setConfirmId(o.order_id); return; }
    setConfirmId(null); setBusy(o.order_id); setErr(null);
    try { await api(`/doctor/orders/${o.order_id}/cancel`, { method: "POST" }); await load(); }
    catch { setErr("Não foi possível cancelar. Tente de novo."); } finally { setBusy(null); }
  };

  const done = async (o: Order) => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(o.order_id); setErr(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/doctor/orders/${o.order_id}/done`, { headers: { Authorization: `Bearer ${t}` }, fields: {}, files: { file: { uri: a.uri, name: a.name || "laudo.pdf", mimeType: a.mimeType || "application/pdf" } } });
      if (!res.ok) throw new Error();
      await load();
    } catch { setErr("Não foi possível enviar o laudo. Tente de novo."); } finally { setBusy(null); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Minhas consultas" noBack />
      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="doctor-screen">
        {!orders ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : orders.length === 0 ? <Text style={styles.t} testID="doctor-empty">Nenhuma consulta por enquanto.</Text> : orders.map((o) => (
          <View key={o.order_id} style={styles.card} testID={`doctor-order-${o.order_id}`}>
            <Text style={styles.h}>{o.client_name || "Cliente"}</Text>
            <Text style={styles.t}>{STATUS[o.status] || o.status}{o.scheduled_at ? `: ${new Date(o.scheduled_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}` : ""}</Text>
            {o.doctor_fee != null && o.status !== "reembolsado" ? <Text style={styles.t} testID={`doctor-fee-${o.order_id}`}>Você recebe: R$ {Number(o.doctor_fee).toFixed(2).replace(".", ",")}</Text> : null}
            {o.status === "agendado" && o.meet_url ? <PrimaryButton testID={`doctor-meet-${o.order_id}`} title="Entrar na consulta por vídeo" variant="secondary" onPress={() => Linking.openURL(o.meet_url!)} /> : null}
            {["agendado", "pago"].includes(o.status) ? <PrimaryButton testID={`doctor-done-${o.order_id}`} title="Consulta realizada: enviar laudo" loading={busy === o.order_id} onPress={() => done(o)} /> : null}
            {o.status === "agendado" ? <PrimaryButton testID={`doctor-cancel-${o.order_id}`} title={confirmId === o.order_id ? "Toque de novo para confirmar o cancelamento" : "Não posso atender: cancelar consulta"} variant="outline" loading={busy === o.order_id} onPress={() => cancel(o)} /> : null}
          </View>
        ))}
        {err ? <Text style={styles.err}>{err}</Text> : null}
        {term && !term.accepted_at ? (
          <View style={styles.term} testID="doctor-term">
            <Text style={styles.termH}>Termo de telemedicina (obrigatório)</Text>
            <Text style={styles.t}>{term.text}</Text>
            <Pressable testID="doctor-term-check" onPress={() => setTermOk(!termOk)} style={styles.checkRow} accessibilityRole="checkbox" accessibilityState={{ checked: termOk }}>
              <MaterialCommunityIcons name={termOk ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
              <Text style={[styles.t, { flex: 1 }]}>Li, declaro e concordo com as regras da telemedicina (Resolução CFM nº 2.314/2022).</Text>
            </Pressable>
            <PrimaryButton testID="doctor-term-accept" title="Aceitar e liberar minha agenda" disabled={!termOk} onPress={acceptTerm} />
          </View>
        ) : null}
        {term?.accepted_at ? <DoctorAgenda /> : null}
        <PrimaryButton testID="doctor-logout" title="Sair" variant="outline" onPress={signOut} />
      </KeyboardAwareScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  term: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface },
  termH: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  checkRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
