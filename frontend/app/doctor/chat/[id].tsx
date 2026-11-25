import { useCallback, useEffect, useRef, useState } from "react";
import { Linking, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedChat, MedChatData } from "@/src/components/MedChat";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ERR: Record<string, string> = {
  laudo_incompleto: "O laudo ainda tem trechos [COMPLETAR]. Preencha antes de assinar.",
  autentique_not_configured: "A assinatura pelo Autentique ainda não está ligada. Avise a equipe.",
  medico_sem_email: "Seu cadastro está sem e-mail. Peça à equipe para completar.",
  autentique_error: "O Autentique não respondeu. Tente de novo em instantes.",
  ia_indisponivel: "A IA não respondeu agora. Tente de novo ou escreva a correlação você mesmo.",
  pedido_curto: "Escreva qual documento ou exame o paciente deve enviar (mínimo 3 letras).",
  consideracoes_curtas: "Escreva primeiro as suas considerações médicas (pelo menos 40 caracteres).",
  confirmacao_pendente: "Confirme que concorda com o laudo final antes de assinar.",
  autentique_qualificada_indisponivel: "A conta do Autentique não permite assinatura qualificada. Avise a equipe.",
};
const READY_REQUESTS = ["Laudo do seu médico (últimos 6 meses)", "Exames de imagem (raio-X, ressonância ou tomografia)", "Exames de sangue recentes",
  "Receitas e remédios que você usa", "Atestados e afastamentos anteriores", "Relatório ou prontuário do hospital", "CAT (acidente de trabalho)", "Foto da parte do corpo afetada"];
const errOf = (e: any) => { const m = String(e?.message || ""); const k = Object.keys(ERR).find((x) => m.includes(x)); return k ? ERR[k] : "Não foi possível concluir. Tente de novo."; };

/** Médico: conversa com o paciente, pede documentos, abre a pasta, faz o laudo com ajuda da IA e assina no Autentique. */
export default function DoctorChat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const orderId = String(id);
  const insets = useSafeAreaInsets();
  const [tab, setTab] = useState<"chat" | "laudo">("chat");
  const [d, setD] = useState<MedChatData | null>(null);
  const [req, setReq] = useState("");
  const [laudo, setLaudo] = useState<string | null>(null);
  const [useAi, setUseAi] = useState(false);
  const [corr, setCorr] = useState("");
  const [finalText, setFinalText] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [concl, setConcl] = useState<"favoravel" | "desfavoravel" | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [aiUsed, setAiUsed] = useState(false);
  const scrollRef = useRef<ScrollView>(null);
  const onData = useCallback((x: MedChatData) => {
    setD(x);
    const o: any = x.order;
    setLaudo((l) => (l === null && o.laudo_text ? o.laudo_text : l));
    setFinalText((v) => v || o.laudo_final_text || "");
    setCorr((v) => v || o.laudo_correlation || "");
    setConcl((c) => c || o.laudo_conclusion || null);
    if (o.laudo_ai_used) { setAiUsed(true); setUseAi(true); }
  }, []);
  useEffect(() => { if (msg || err) scrollRef.current?.scrollTo({ y: 0, animated: true }); }, [msg, err]);
  const hasPh = (t: string) => /\[\s*completar/i.test(t);

  const run = async (key: string, fn: () => Promise<void>) => { setBusy(key); setErr(null); setMsg(null); try { await fn(); } catch (e) { setErr(errOf(e)); } finally { setBusy(null); } };
  const requestDoc = (preset?: string) => run(preset ? `pre-${preset}` : "req", async () => {
    const text = (preset || req).trim();
    if (text.length < 3) throw new Error("pedido_curto");
    await api(`/doctor/orders/${orderId}/exam-requests`, { method: "POST", body: JSON.stringify({ text }) });
    if (!preset) setReq("");
    setMsg(`Pedido enviado no chat: "${text}". O paciente recebeu aviso no app e por e-mail.`);
  });
  const folder = () => run("folder", async () => { const r = await api<{ url: string }>(`/med-chat/${orderId}/folder-link`, { method: "POST" }); Linking.openURL(r.url); setMsg("Link da pasta aberto (vale 24 horas)."); });
  const draft = () => run("draft", async () => {
    const r = await api<{ text: string }>(`/doctor/med/${orderId}/laudo-draft`, { method: "POST", body: JSON.stringify({ considerations: laudo || "" }) });
    setCorr(r.text); setAiUsed(true); setAgreed(false); setMsg("Correlação previdenciária sugerida pela IA. Revise e ajuste antes de assinar.");
  });
  const sign = () => run("sign", async () => {
    if (!concl) { setErr("Escolha o parecer: favorável ou desfavorável."); return; }
    if (finalText.trim().length < 20) { setErr("Escreva o resultado final (mínimo 20 caracteres)."); return; }
    if (!agreed) { setErr("Confirme que concorda com o laudo final antes de assinar."); return; }
    if (hasPh((laudo || "") + corr + finalText)) { setErr("Ainda há trechos [COMPLETAR] no laudo. Preencha ou apague antes de assinar."); return; }
    const r = await api<{ link?: string }>(`/doctor/med/${orderId}/laudo`, { method: "POST", body: JSON.stringify({ text: laudo || "", conclusion: concl, final_text: finalText, correlation: corr, ai_used: aiUsed && !!corr.trim(), agreed }) });
    if (r.link) Linking.openURL(r.link);
    setReload((n) => n + 1);
    setMsg((r.link ? "Laudo aberto no Autentique." : "O Autentique enviou o laudo para o seu e-mail.") + " Assine com o seu certificado digital. Depois de assinado, o paciente recebe e o atendimento fica inativo.");
  });
  const refresh = () => run("refresh", async () => { const r = await api<{ status: string }>(`/doctor/med/${orderId}/laudo/refresh`, { method: "POST" }); setReload((n) => n + 1); setMsg(r.status === "laudo_enviado" ? "Assinatura confirmada. Laudo entregue ao paciente." : "Ainda aguardando a sua assinatura no Autentique."); });

  const st = d?.order.status;
  const editable = st === "pago" || st === "agendado" || st === "laudo_assinando";
  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title={d?.order.client_name || "Atendimento"} />
      <View style={styles.tabs}>
        {(["chat", "laudo"] as const).map((k) => (
          <Pressable key={k} testID={`doctor-chat-tab-${k}`} onPress={() => setTab(k)} style={[styles.tab, tab === k && styles.tabOn]}>
            <Text style={[styles.tabT, tab === k && { color: colors.onBrandPrimary }]}>{k === "chat" ? "Conversa" : "Documentos e laudo"}</Text>
          </Pressable>
        ))}
      </View>
      <KeyboardAvoidingView behavior="padding" style={tab === "chat" ? { flex: 1 } : styles.hidden}>
        <MedChat orderId={orderId} onData={onData} reloadKey={reload} />
      </KeyboardAvoidingView>
      {tab === "chat" ? null : (
        <ScrollView ref={scrollRef} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl }} keyboardShouldPersistTaps="handled" testID="doctor-laudo-panel">
          {d?.benefit ? <Text style={styles.t} testID="doctor-benefit">Análise previdenciária: <Text style={{ fontWeight: "800" }}>{d.benefit}</Text></Text> : null}
          {msg ? <Text style={styles.ok} testID="doctor-panel-ok">{msg}</Text> : null}
          {err ? <Text style={styles.err} testID="doctor-panel-error">{err}</Text> : null}
          <View style={styles.card}>
            <Text style={styles.h}>Documentos do paciente</Text>
            <PrimaryButton testID="doctor-folder-link" title="Abrir a pasta com os documentos" variant="secondary" loading={busy === "folder"} onPress={folder}
              icon={<MaterialCommunityIcons name="folder-account" size={24} color={colors.onBrandPrimary} />} />
            {editable ? (<>
              <Text style={styles.label}>Pedir um documento ou exame</Text>
              <Text style={styles.note}>Pedidos prontos (um toque envia):</Text>
              <View style={styles.presets} testID="doctor-request-presets">
                {READY_REQUESTS.map((t, i) => (
                  <Pressable key={t} testID={`doctor-preset-${i}`} onPress={() => requestDoc(t)} disabled={!!busy} style={[styles.preset, busy === `pre-${t}` && { opacity: 0.5 }]} accessibilityRole="button">
                    <Text style={styles.presetT}>{t}</Text>
                  </Pressable>
                ))}
              </View>
              <Text style={styles.note}>Ou escreva outro pedido:</Text>
              <TextInput testID="doctor-request-input" style={styles.input} value={req} onChangeText={setReq} placeholder="Ex.: Ressonância da coluna lombar" placeholderTextColor={colors.muted} maxLength={300} />
              <PrimaryButton testID="doctor-request-send" title="Pedir ao paciente" variant="outline" loading={busy === "req"} onPress={() => requestDoc()} />
            </>) : null}
          </View>
          <View style={styles.card}>
            <Text style={styles.h}>Laudo médico</Text>
            {!editable ? (
              <Text style={styles.t} testID="doctor-laudo-done">{st === "laudo_enviado" || st === "medico_pago" ? `Laudo assinado e entregue. Parecer: ${d?.order.laudo_conclusion === "favoravel" ? "favorável" : "desfavorável"}. Atendimento inativo.` : "Atendimento cancelado. Não há laudo a emitir."}</Text>
            ) : (<>
              <Text style={styles.label}>1. Considerações médicas (escritas por você)</Text>
              <TextInput testID="doctor-laudo-text" style={[styles.input, styles.area]} value={laudo || ""} onChangeText={(v) => { setLaudo(v); setAgreed(false); }}
                multiline placeholder="História clínica, exame, exames analisados, diagnóstico (CID), limitações e capacidade para o trabalho" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>2. Correlação com os requisitos previdenciários</Text>
              <Pressable testID="doctor-use-ai" onPress={() => { setUseAi(!useAi); setAgreed(false); }} style={styles.checkRow} accessibilityRole="switch" accessibilityState={{ checked: useAi }}>
                <MaterialCommunityIcons name={useAi ? "toggle-switch" : "toggle-switch-off-outline"} size={40} color={useAi ? colors.brandPrimary : colors.muted} />
                <Text style={[styles.t, { flex: 1 }]}>{useAi ? "Usar a IA para sugerir a correlação" : "Não usar IA (escrevo eu mesmo)"}</Text>
              </Pressable>
              {useAi ? <PrimaryButton testID="doctor-laudo-draft" title="Sugerir correlação com IA" variant="outline" loading={busy === "draft"} disabled={!laudo || laudo.trim().length < 40} onPress={draft}
                icon={<MaterialCommunityIcons name="robot" size={24} color={colors.brandPrimary} />} /> : null}
              {useAi ? <Text style={styles.note}>A IA só liga as suas considerações aos requisitos do benefício pedido. Ela não faz diagnóstico nem decide o resultado.</Text> : null}
              <TextInput testID="doctor-laudo-correlation" style={[styles.input, styles.area]} value={corr} onChangeText={(v) => { setCorr(v); setAgreed(false); }}
                multiline placeholder="Requisitos do benefício e o que os achados mostram (opcional)" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>3. Resultado final (escrito por você)</Text>
              <TextInput testID="doctor-laudo-final" style={[styles.input, styles.area, { minHeight: 120 }]} value={finalText} onChangeText={(v) => { setFinalText(v); setAgreed(false); }}
                multiline placeholder="Sua conclusão médica" placeholderTextColor={colors.muted} />
              <Text style={styles.label}>Parecer final</Text>
              <View style={{ flexDirection: "row", gap: spacing.sm }}>
                {(["favoravel", "desfavoravel"] as const).map((c) => (
                  <Pressable key={c} testID={`doctor-concl-${c}`} onPress={() => { setConcl(c); setAgreed(false); }} style={[styles.concl, concl === c && styles.conclOn]} accessibilityRole="radio" accessibilityState={{ checked: concl === c }}>
                    <Text style={[styles.tabT, concl === c && { color: colors.onBrandPrimary }]}>{c === "favoravel" ? "Favorável" : "Desfavorável"}</Text>
                  </Pressable>
                ))}
              </View>
              <Pressable testID="doctor-laudo-agree" onPress={() => setAgreed(!agreed)} style={styles.checkRow} accessibilityRole="checkbox" accessibilityState={{ checked: agreed }}>
                <MaterialCommunityIcons name={agreed ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
                <Text style={[styles.t, { flex: 1 }]}>Revisei e concordo com o laudo final, que é de minha responsabilidade.</Text>
              </Pressable>
              {hasPh((laudo || "") + corr + finalText) ? <Text style={styles.err} testID="doctor-laudo-placeholder">Ainda há trechos [COMPLETAR]. Preencha antes de assinar.</Text> : null}
              <PrimaryButton testID="doctor-laudo-sign" title="Assinar com certificado (Autentique)" loading={busy === "sign"} disabled={!laudo || laudo.trim().length < 80 || !agreed || !concl || finalText.trim().length < 20 || hasPh((laudo || "") + corr + finalText)} onPress={sign} />
              {st === "laudo_assinando" ? (<>
                {d?.order.autentique_link ? <PrimaryButton testID="doctor-laudo-open-sign" title="Abrir o laudo para assinar" variant="secondary" onPress={() => Linking.openURL(d.order.autentique_link!)} /> : null}
                <PrimaryButton testID="doctor-laudo-refresh" title="Já assinei: conferir" variant="outline" loading={busy === "refresh"} onPress={refresh} />
              </>) : null}
              <Text style={styles.note}>O laudo é de responsabilidade do médico (Código de Ética Médica e Resolução CFM nº 2.314/2022). Positivo ou negativo, o atendimento fica inativo depois da assinatura.</Text>
            </>)}
          </View>
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  hidden: { height: 0, overflow: "hidden" },
  tabs: { flexDirection: "row", gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.sm },
  tab: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  tabOn: { backgroundColor: colors.brandPrimary },
  tabT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textAlign: "center", paddingHorizontal: spacing.xs },
  area: { minHeight: 200, textAlignVertical: "top", paddingTop: spacing.sm },
  presets: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  preset: { maxWidth: "100%", minHeight: 44, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, borderRadius: 22, borderWidth: 2, borderColor: colors.brandPrimary, justifyContent: "center" },
  presetT: { flexShrink: 1, fontSize: 15, fontWeight: "700", color: colors.brandPrimary },
  checkRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  input: { minWidth: 0, minHeight: 52, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  concl: { flex: 1, minHeight: 52, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  conclOn: { backgroundColor: colors.brandPrimary },
  ok: { color: colors.success, fontSize: fontSize.base, fontWeight: "700" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  note: { fontSize: fontSize.sm, color: colors.muted },
});
