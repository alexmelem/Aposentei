import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { fmtDate } from "@/src/utils/format";

const STATUSES = [
  { key: "aguardando_advogado", label: "Aguardando" },
  { key: "confirmado", label: "Confirmado" },
  { key: "concluido", label: "Concluído" },
  { key: "cancelado", label: "Cancelado" },
];

export default function AdminRequest() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [req, setReq] = useState<any>(null);
  const [lawyers, setLawyers] = useState<any[]>([]);
  const [lawyerId, setLawyerId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [link, setLink] = useState("");
  const [savingLink, setSavingLink] = useState(false);
  const [linkMsg, setLinkMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const saveLink = async () => {
    setSavingLink(true); setLinkMsg(null);
    try { await api(`/admin/appointments/${id}/meet-link`, { method: "POST", body: JSON.stringify({ url: link.trim() }) }); setLinkMsg({ ok: true, text: "Novo link enviado. O cliente foi avisado." }); setLink(""); await load(); }
    catch (e: any) { setLinkMsg({ ok: false, text: e.message === "link_invalido" ? "Link inválido. Ele precisa começar com https://" : "Erro ao salvar o link." }); } finally { setSavingLink(false); }
  };

  const load = useCallback(async () => {
    const [rows, lws] = await Promise.all([api<any[]>("/admin/requests"), api<any[]>("/lawyers")]);
    const r = rows.find((x) => x.appointment_id === id);
    setReq(r); setLawyers(lws); setLawyerId(r?.lawyer_id || null);
  }, [id]);
  useFocusEffect(useCallback(() => { load().catch(() => {}); }, [load]));

  const assign = async () => {
    if (!lawyerId) return;
    setSaving(true); setMsg(null);
    try { await api(`/admin/appointments/${id}/assign`, { method: "POST", body: JSON.stringify({ lawyer_id: lawyerId }) }); setMsg("Advogado encaminhado. Convite enviado pelo Google Agenda (se conectado)."); await load(); }
    catch { setMsg("Erro ao encaminhar."); } finally { setSaving(false); }
  };
  const setStatus = async (s: string) => {
    setMsg(null);
    try { await api(`/admin/appointments/${id}/status`, { method: "POST", body: JSON.stringify({ status: s }) }); setMsg("Situação atualizada."); await load(); } catch { setMsg("Erro ao mudar a situação."); }
  };

  if (!req) return <View style={styles.root}><ScreenHeader title="Pedido de ajuda" /><View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View></View>;

  return (
    <View style={styles.root}>
      <ScreenHeader title={req.client?.name || "Pedido de ajuda"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <View style={styles.card}>
          <Text style={styles.big} testID="admin-req-date">{fmtDate(req.scheduled_at)}</Text>
          <Text style={styles.line}>Etapa: {req.step || req.topic}</Text>
          {req.note ? <Text style={styles.line}>Observação: {req.note}</Text> : null}
          <Text style={styles.line}>Cliente: {req.client?.email} {req.client?.phone ? `· ${req.client.phone}` : ""}</Text>
          {req.client_response ? <Text style={[styles.line, { fontWeight: "800", color: req.client_response === "remarcar" ? colors.error : colors.success }]} testID="admin-req-rsvp">{req.client_response === "remarcar" ? "Cliente pediu para remarcar" : "Cliente confirmou presença"}</Text> : null}
          {req.meet_link ? <PrimaryButton testID="admin-req-meet" title={req.meet_link.includes("meet.google.com") ? "Abrir Google Meet" : "Abrir sala da reunião"} variant="outline" onPress={() => Linking.openURL(req.meet_link)} /> : <Text style={styles.muted}>Ainda sem link da reunião.</Text>}
          <Text style={styles.label}>Enviar novo link (se precisar trocar)</Text>
          <TextInput testID="admin-req-link-input" style={styles.input} value={link} onChangeText={setLink} placeholder="https://meet.google.com/..." placeholderTextColor={colors.muted} autoCapitalize="none" keyboardType="url" />
          <PrimaryButton testID="admin-req-link-save" title="Enviar novo link ao cliente" variant="secondary" onPress={saveLink} loading={savingLink} disabled={!link.trim()} />
          {linkMsg ? <Text style={[styles.msg, { color: linkMsg.ok ? colors.success : colors.error }]} testID="admin-req-link-msg">{linkMsg.text}</Text> : null}
          <PrimaryButton testID="admin-req-client" title="Ver ficha do cliente" variant="outline" onPress={() => router.push(`/admin/client/${req.user_id}`)} />
        </View>
        {req.summary ? <View style={styles.card}><Text style={styles.h}>Informações encaminhadas</Text><Text style={styles.line} selectable>{req.summary}</Text></View> : null}
        <View style={styles.card} testID="admin-req-docs">
          <Text style={styles.h}>Documentos enviados ({req.documents?.length || 0})</Text>
          {(req.documents || []).map((d: any) => (
            <Pressable key={d.doc_id} testID={`admin-req-doc-${d.doc_id}`} style={styles.docRow} onPress={async () => { const t = await getToken(); Linking.openURL(`${API_URL}/api/admin/files/${d.doc_id}?token=${encodeURIComponent(t || "")}`); }}>
              <MaterialCommunityIcons name="file-eye" size={24} color={colors.brandSecondary} />
              <Text style={styles.line}>{d.detected_type || d.kind} · {new Date(d.created_at).toLocaleDateString("pt-BR")}</Text>
            </Pressable>
          ))}
          {!req.documents?.length ? <Text style={styles.muted}>Nenhum documento enviado ainda.</Text> : null}
        </View>

        <Text style={styles.h}>Encaminhar para advogado</Text>
        <View style={styles.wrap}>
          {lawyers.map((l) => (
            <Pressable key={l.lawyer_id} testID={`assign-${l.lawyer_id}`} onPress={() => setLawyerId(l.lawyer_id)} style={[styles.opt, lawyerId === l.lawyer_id && styles.on]}>
              <Text style={[styles.optText, lawyerId === l.lawyer_id && styles.onText]}>{l.name}</Text>
            </Pressable>
          ))}
        </View>
        {msg ? <Text style={styles.msg} testID="admin-req-msg">{msg}</Text> : null}
        <PrimaryButton testID="admin-req-assign" title="Encaminhar" onPress={assign} loading={saving} disabled={!lawyerId} />

        <Text style={styles.h}>Situação</Text>
        <View style={styles.wrap}>
          {STATUSES.map((s) => (
            <Pressable key={s.key} testID={`status-${s.key}`} onPress={() => setStatus(s.key)} style={[styles.opt, req.status === s.key && styles.on]}>
              <Text style={[styles.optText, req.status === s.key && styles.onText]}>{s.label}</Text>
            </Pressable>
          ))}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  big: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textTransform: "capitalize" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  line: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginTop: spacing.xs },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  opt: { minHeight: 48, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  on: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  optText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  onText: { color: colors.onBrandPrimary },
  msg: { fontSize: fontSize.base, color: colors.success, fontWeight: "700" },
  docRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48 },
});
