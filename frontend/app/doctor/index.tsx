import { SwitchProfile } from "@/src/components/SwitchProfile";
import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import * as DocumentPicker from "expo-document-picker";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { useAuth } from "@/src/utils/auth";
import { DoctorAgenda } from "@/src/components/DoctorAgenda";
import { ProMural } from "@/src/components/ProMural";
import { ProSessions } from "@/src/components/ProSessions";

type Order = { drive_url?: string | null; deadline_at?: string | null; active?: boolean; unread?: number; order_id: string; client_name?: string; status: string; scheduled_at?: string | null; meet_url?: string | null; doctor_fee?: number; laudo_signer?: string | null; exam_requests?: { request_id: string; text: string; created_at: string }[] };
type Exam = { doc_id: string; kind: string; filename: string; created_at?: string };
const STATUS: Record<string, string> = { pago: "Paga — chat aberto (o paciente pode marcar um horário)", agendado: "Consulta agendada", laudo_enviado: "Laudo enviado — pagamento liberado", laudo_assinando: "Laudo aguardando a sua assinatura no Autentique", medico_pago: "Pago ao médico", reembolsado: "Cancelada — valor devolvido ao cliente" };
const SIGN_ERRORS: Record<string, string> = {
  laudo_precisa_pdf: "Envie o laudo em PDF.",
  laudo_sem_assinatura: "Este PDF não tem assinatura digital. Assine com o seu certificado ICP-Brasil (ex.: VIDaaS, BirdID, token) e envie de novo.",
  assinatura_nao_icp: "A assinatura deste PDF não é de certificado ICP-Brasil. O CFM exige certificado ICP-Brasil para documentos de telemedicina.",
  laudo_alterado: "O PDF foi alterado depois de assinado ou a assinatura não confere com o conteúdo. Assine de novo a versão final e envie.",
  arquivo_grande: "O PDF passa de 20 MB. Envie um arquivo menor.",
};

/** Área do médico: consultas agendadas, informar realização e enviar o laudo. */
export default function DoctorScreen() {
  const insets = useSafeAreaInsets();
  const { signOut } = useAuth();
  const router = useRouter();
  const [seg, setSeg] = useState<"ativos" | "inativos">("ativos");
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [signErr, setSignErr] = useState<{ id: string; text: string } | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [term, setTerm] = useState<{ text: string; accepted_at?: string | null } | null>(null);
  const [termOk, setTermOk] = useState(false);
  const [exams, setExams] = useState<Record<string, Exam[]>>({});
  const showExams = async (o: Order) => {
    if (exams[o.order_id]) { const n = { ...exams }; delete n[o.order_id]; setExams(n); return; }
    setBusy(o.order_id); setErr(null);
    try { const list = await api<Exam[]>(`/doctor/orders/${o.order_id}/exams`); setExams((e) => ({ ...e, [o.order_id]: list })); }
    catch { setErr("Não foi possível carregar os exames."); } finally { setBusy(null); }
  };
  const openExam = async (o: Order, d: Exam) => {
    try { const r = await api<{ url: string }>(`/doctor/orders/${o.order_id}/exams/${d.doc_id}/link`, { method: "POST" }); Linking.openURL(r.url); }
    catch { setErr("Não foi possível abrir o exame."); }
  };
  const [reqText, setReqText] = useState<Record<string, string>>({});
  const [reqOk, setReqOk] = useState<string | null>(null);
  const requestExam = async (o: Order) => {
    const text = (reqText[o.order_id] || "").trim();
    if (text.length < 3) { setErr("Escreva qual exame o paciente deve enviar."); return; }
    setBusy(o.order_id); setErr(null); setReqOk(null);
    try { await api(`/doctor/orders/${o.order_id}/exam-requests`, { method: "POST", body: JSON.stringify({ text }) }); setReqText((r) => ({ ...r, [o.order_id]: "" })); setReqOk(o.order_id); await load(); }
    catch { setErr("Não foi possível enviar o pedido de exame."); } finally { setBusy(null); }
  };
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
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(o.order_id); setErr(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/doctor/orders/${o.order_id}/done`, { headers: { Authorization: `Bearer ${t}` }, fields: {}, files: { file: { uri: a.uri, name: a.name || "laudo.pdf", mimeType: "application/pdf" } } });
      if (!res.ok) {
        let code = ""; try { code = (await res.json())?.detail || ""; } catch { /* sem corpo */ }
        setSignErr({ id: o.order_id, text: SIGN_ERRORS[code] || "Não foi possível enviar o laudo. Tente de novo." });
        return;
      }
      await load();
    } catch { setErr("Não foi possível enviar o laudo. Tente de novo."); } finally { setBusy(null); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus atendimentos" noBack />
      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="doctor-screen">
        <PrimaryButton testID="doctor-finance" title="Meu financeiro" variant="outline" onPress={() => router.push("/doctor/finance" as any)}
          icon={<MaterialCommunityIcons name="cash-multiple" size={24} color={colors.brandPrimary} />} />
        <ProMural kind="doctor" />
        <ProSessions />
        <View style={styles.segRow} testID="doctor-segments">
          {(["ativos", "inativos"] as const).map((k) => {
            const n = (orders || []).filter((o) => (k === "ativos") === !!o.active).length;
            return (
              <Pressable key={k} testID={`doctor-seg-${k}`} onPress={() => setSeg(k)} style={[styles.seg, seg === k && styles.segOn]} accessibilityRole="tab" accessibilityState={{ selected: seg === k }}>
                <Text style={[styles.segT, seg === k && { color: colors.onBrandPrimary }]}>{k === "ativos" ? "Ativos" : "Inativos"} ({n})</Text>
              </Pressable>
            );
          })}
        </View>
        {!orders ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : orders.filter((o) => (seg === "ativos") === !!o.active).length === 0 ? <Text style={styles.t} testID="doctor-empty">{seg === "ativos" ? "Nenhum atendimento ativo agora. Você recebe aviso no celular e por e-mail quando chegar um novo." : "Nenhum atendimento encerrado ainda."}</Text> : orders.filter((o) => (seg === "ativos") === !!o.active).map((o) => (
          <View key={o.order_id} style={styles.card} testID={`doctor-order-${o.order_id}`}>
            <Text style={styles.h}>{o.client_name || "Cliente"}</Text>
            {o.deadline_at ? <Text style={[styles.t, { fontWeight: "800", color: new Date(o.deadline_at) < new Date() ? colors.error : colors.warning }]} testID={`doctor-deadline-${o.order_id}`}>Prazo: {new Date(o.deadline_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}{new Date(o.deadline_at) < new Date() ? " (vencido)" : ""}</Text> : null}
            <PrimaryButton testID={`doctor-open-chat-${o.order_id}`} title={o.active ? `Abrir atendimento${o.unread ? ` (${o.unread} nova${o.unread > 1 ? "s" : ""})` : ""}` : "Ver conversa e laudo"} onPress={() => router.push(`/doctor/chat/${o.order_id}` as any)}
              icon={<MaterialCommunityIcons name="chat-processing" size={24} color={colors.onBrandPrimary} />} />
            {o.drive_url ? <PrimaryButton testID={`doctor-drive-${o.order_id}`} title="Pasta no Google Drive" variant="outline" onPress={() => Linking.openURL(o.drive_url!)}
              icon={<MaterialCommunityIcons name="google-drive" size={24} color={colors.brandPrimary} />} /> : null}
            <Text style={styles.t}>{STATUS[o.status] || o.status}{o.scheduled_at ? `: ${new Date(o.scheduled_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}` : ""}</Text>
            {o.doctor_fee != null && o.status !== "reembolsado" ? <Text style={styles.t} testID={`doctor-fee-${o.order_id}`}>Você recebe: R$ {Number(o.doctor_fee).toFixed(2).replace(".", ",")}</Text> : null}
            {["agendado", "pago", "laudo_enviado"].includes(o.status) ? <PrimaryButton testID={`doctor-exams-${o.order_id}`} title={exams[o.order_id] ? "Esconder exames do paciente" : "Ver exames do paciente"} variant="outline" loading={busy === o.order_id && !exams[o.order_id]} onPress={() => showExams(o)} /> : null}
            {exams[o.order_id] ? (exams[o.order_id].length === 0 ? <Text style={styles.t} testID={`doctor-exams-empty-${o.order_id}`}>O paciente ainda não enviou exames. Ele recebe um lembrete 2 dias antes da consulta.</Text> : exams[o.order_id].map((d) => (
              <Pressable key={d.doc_id} onPress={() => openExam(o, d)} style={styles.exam} accessibilityRole="link" testID={`doctor-exam-${d.doc_id}`}>
                <MaterialCommunityIcons name="file-document-outline" size={24} color={colors.brandPrimary} />
                <Text style={[styles.t, { flex: 1 }]} numberOfLines={2}>{d.filename}</Text>
                <MaterialCommunityIcons name="open-in-new" size={20} color={colors.muted} />
              </Pressable>
            ))) : null}
            {o.active ? (
              <View style={{ gap: spacing.xs }} testID={`doctor-exam-request-${o.order_id}`}>
                <Text style={styles.label}>Pedir um exame ao paciente</Text>
                {(o.exam_requests || []).map((r) => <Text key={r.request_id} style={styles.t} testID={`doctor-exam-requested-${r.request_id}`}>• Pedido: {r.text}</Text>)}
                <TextInput testID={`doctor-exam-request-input-${o.order_id}`} style={styles.input} value={reqText[o.order_id] || ""} onChangeText={(v) => setReqText((r) => ({ ...r, [o.order_id]: v }))}
                  placeholder="Ex.: Ressonância da coluna lombar" placeholderTextColor={colors.muted} maxLength={300} />
                <PrimaryButton testID={`doctor-exam-request-send-${o.order_id}`} title="Pedir exame ao paciente" variant="outline" loading={busy === o.order_id} onPress={() => requestExam(o)} />
                {reqOk === o.order_id ? <Text style={[styles.t, { color: colors.success, fontWeight: "700" }]} testID={`doctor-exam-request-ok-${o.order_id}`}>Pedido enviado. O paciente recebeu aviso no app e por e-mail.</Text> : null}
              </View>
            ) : null}
            {["agendado", "pago"].includes(o.status) ? (
              <View style={styles.signBox} testID={`doctor-sign-box-${o.order_id}`}>
                <Text style={styles.label}>Laudo assinado digitalmente (CFM)</Text>
                <Text style={styles.t}>1. Faça o laudo em PDF com seu nome, CRM/UF, data, CID e conclusão.{"\n"}2. Assine com seu certificado ICP-Brasil (VIDaaS, BirdID, token ou cartão).{"\n"}3. Envie aqui o PDF assinado. O app confere a assinatura antes de entregar ao paciente.</Text>
                <Text style={styles.link} onPress={() => Linking.openURL("https://validar.iti.gov.br")} accessibilityRole="link" testID={`doctor-iti-${o.order_id}`}>Conferir assinatura no validador oficial (validar.iti.gov.br)</Text>
                <PrimaryButton testID={`doctor-done-${o.order_id}`} title="Enviar laudo assinado (PDF)" loading={busy === o.order_id} onPress={() => { setSignErr(null); done(o); }} />
                {signErr?.id === o.order_id ? <Text style={styles.err} testID={`doctor-sign-error-${o.order_id}`}>{signErr.text}</Text> : null}
              </View>
            ) : null}
            {o.laudo_signer ? <Text style={[styles.t, { color: colors.success, fontWeight: "700" }]} testID={`doctor-signed-${o.order_id}`}>Laudo assinado digitalmente por {o.laudo_signer} (ICP-Brasil).</Text> : null}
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
        <SwitchProfile />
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
  exam: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  label: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  signBox: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  link: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline", paddingVertical: spacing.xs },
  segRow: { flexDirection: "row", gap: spacing.sm },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
