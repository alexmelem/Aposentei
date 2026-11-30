import { router, useFocusEffect } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, AppState, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import { useAudioRecorder, useAudioRecorderState, RecordingPresets, getRecordingPermissionsAsync, requestRecordingPermissionsAsync, setAudioModeAsync } from "expo-audio";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { PrimaryButton } from "@/src/components/PrimaryButton";

const NO_LAWYER = "Para conversar com um advogado, escolha um advogado cadastrado e contrate direto com ele.";
export type MedMsg = { msg_id: string; sender: string; sender_name?: string; text: string; created_at: string; doc_id?: string; filename?: string; content_type?: string };
export type MedChatData = {
  role: "paciente" | "medico" | "equipe"; active: boolean; deadline_at?: string | null; can_send: boolean; consent_required: boolean; consent_text: string; consent_at?: string | null;
  benefit?: string; messages: MedMsg[];
  order: { order_id: string; client_name?: string; doctor_name?: string; status: string; laudo_conclusion?: string; laudo_text?: string; autentique_link?: string; laudo_doc_id?: string };
};

const LOAD_ERR = "Não foi possível carregar a conversa.";
const hhmm = (d: string) => new Date(d).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" });

/** Conversa do atendimento médico (paciente, médico e equipe). Atualiza sozinha a cada 6 segundos. */
export function MedChat({ orderId, onData, reloadKey = 0, base = "/med-chat", kind = "med" }: { orderId: string; onData?: (d: MedChatData) => void; reloadKey?: number; base?: string; kind?: "med" | "legal" }) {
  const legal = kind === "legal";
  const [d, setD] = useState<MedChatData | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [agree, setAgree] = useState(false);
  const [purpose, setPurpose] = useState(false);
  const scroll = useRef<ScrollView>(null);
  const count = useRef(0);
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const rec = useAudioRecorderState(recorder, 1000);
  const [micDenied, setMicDenied] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await api<MedChatData>(`${base}/${orderId}`);
      setD(r); onData?.(r); setErr((e) => (e === LOAD_ERR ? null : e));
      if (r.messages.length !== count.current) { count.current = r.messages.length; setTimeout(() => scroll.current?.scrollToEnd({ animated: true }), 80); }
    } catch (e: any) {
      // Sem advogado contratado: o cliente vê o motivo, e não um erro genérico
      setErr(base === "/legal-chat" && /404|403|not_found|sem_plano/.test(String(e?.message || "")) ? NO_LAWYER : LOAD_ERR);
    }
  }, [orderId, onData, base]);
  // Atualiza a cada 6 s só com a tela aberta e o app em uso (economiza bateria, dados e memória)
  useFocusEffect(useCallback(() => {
    load();
    const t = setInterval(() => { if (AppState.currentState === "active") load(); }, 6000);
    const sub = AppState.addEventListener("change", (st) => { if (st === "active") load(); });
    return () => { clearInterval(t); sub.remove(); };
  }, [load, reloadKey]));

  const send = async () => {
    const t = text.trim();
    if (!t) return;
    setBusy(true); setErr(null);
    try { await api(`${base}/${orderId}/messages`, { method: "POST", body: JSON.stringify({ text: t }) }); setText(""); await load(); }
    catch { setErr("Não foi possível enviar. Tente de novo."); } finally { setBusy(false); }
  };
  type UpFile = { uri: string; name?: string; mimeType?: string };
  const [askReq, setAskReq] = useState<{ file: UpFile; kind: string } | null>(null);
  const reqs: { req_id: string; doc: string }[] = (d as any)?.doc_requests || [];
  // Chat jurídico: se o advogado pediu documentos, o cliente diz a qual pedido o arquivo responde
  const upload = async (file: UpFile, kind: string) => {
    if (legal && d?.role === "paciente" && reqs.length) { setAskReq({ file, kind }); return; }
    await doUpload(file, kind, "");
  };
  const doUpload = async (file: UpFile, kind: string, reqId: string) => {
    setAskReq(null); setBusy(true); setErr(null);
    try {
      const tok = await getToken();
      const res = await uploadForm(`${API_URL}/api${base}/${orderId}/files`, { headers: { Authorization: `Bearer ${tok}` }, fields: reqId ? { kind, req_id: reqId } : { kind }, files: { file } });
      if (!res.ok) throw new Error();
      await load();
    } catch { setErr("Não foi possível enviar o arquivo (foto ou PDF de até 20 MB)."); } finally { setBusy(false); }
  };
  const toggleAudio = async () => {
    setErr(null);
    if (rec.isRecording) {
      try { await recorder.stop(); } catch {}
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
      const uri = recorder.uri;
      if (!uri) { setErr("Não gravou nada. Tente de novo."); return; }
      setBusy(true);
      try {
        const tok = await getToken();
        const res = await uploadForm(`${API_URL}/api${base}/${orderId}/audio`, { headers: { Authorization: `Bearer ${tok}` }, files: { audio: Platform.OS === "web" ? { uri, name: "audio.webm", mimeType: "audio/webm" } : { uri, name: "audio.m4a", mimeType: "audio/mp4" } } });
        if (!res.ok) throw new Error();
        await load();
      } catch { setErr("Não foi possível enviar o áudio. Fale por pelo menos 2 segundos e tente de novo."); } finally { setBusy(false); }
      return;
    }
    let perm = await getRecordingPermissionsAsync();
    if (!perm.granted && perm.canAskAgain) perm = await requestRecordingPermissionsAsync();
    if (!perm.granted) { setMicDenied(true); return; }
    setMicDenied(false);
    try { await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }); await recorder.prepareToRecordAsync(); recorder.record(); }
    catch { setErr("Não foi possível usar o microfone."); }
  };
  const pickPhoto = async (camera: boolean) => {
    const perm = camera ? await ImagePicker.getCameraPermissionsAsync() : await ImagePicker.getMediaLibraryPermissionsAsync();
    let ok = perm.granted;
    if (!ok && perm.canAskAgain) ok = (camera ? await ImagePicker.requestCameraPermissionsAsync() : await ImagePicker.requestMediaLibraryPermissionsAsync()).granted;
    if (!ok) { setErr(camera ? "Para tirar a foto, libere a câmera nos Ajustes do celular." : "Para escolher a foto, libere as fotos nos Ajustes do celular."); return; }
    const r = camera ? await ImagePicker.launchCameraAsync({ quality: 0.7 }) : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
    if (!r.canceled && r.assets?.[0]) upload({ uri: r.assets[0].uri, name: r.assets[0].fileName || "foto.jpg", mimeType: r.assets[0].mimeType || "image/jpeg" }, legal ? "outros" : "foto_paciente");
  };
  const pickPdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) upload({ uri: r.assets[0].uri, name: r.assets[0].name, mimeType: r.assets[0].mimeType || "application/pdf" }, legal ? "outros" : "exame");
  };
  const openFile = async (m: MedMsg) => {
    try { const r = await api<{ url: string }>(`${base}/${orderId}/files/${m.doc_id}/link`, { method: "POST" }); Linking.openURL(r.url); }
    catch { setErr("Não foi possível abrir o arquivo."); }
  };
  const consent = async () => {
    try { await api(`${base}/${orderId}/consent`, { method: "POST", body: JSON.stringify({ purpose_ack: true }) }); await load(); } catch { setErr("Não foi possível registrar. Tente de novo."); }
  };

  if (!d) return <View style={styles.center}>{err === NO_LAWYER ? (
    <View style={{ gap: spacing.md, alignItems: "center" }} testID="medchat-no-lawyer">
      <Text style={[styles.err, { color: colors.onSurface }]}>{err}</Text>
      <PrimaryButton testID="medchat-go-pros" title="Ver advogados cadastrados" onPress={() => router.push("/profissionais" as any)} />
    </View>
  ) : err ? <Text style={styles.err}>{err}</Text> : <ActivityIndicator size="large" color={colors.brandPrimary} />}</View>;
  const mine = d.role === "paciente" ? "paciente" : d.role === "medico" ? "medico" : "";

  if (d.consent_required) {
    return (
      <ScrollView contentContainerStyle={styles.consent} testID="medchat-consent">
        <MaterialCommunityIcons name="shield-lock" size={40} color={colors.brandPrimary} />
        <Text style={styles.h}>{legal ? "Antes de conversar com o advogado" : "Antes de conversar com o médico"}</Text>
        <Text style={styles.t}>{d.consent_text}</Text>
        <Pressable testID="medchat-consent-check" onPress={() => setAgree(!agree)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
          <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
          <Text style={[styles.t, { flex: 1 }]}>{legal ? "Li e concordo com os termos do atendimento jurídico (OAB e OAB/PA) e com o uso dos meus dados neste atendimento." : "Li e concordo com a teleconsulta e com o uso dos meus dados de saúde neste atendimento."}</Text>
        </Pressable>
        <Pressable testID="medchat-purpose-check" onPress={() => setPurpose(!purpose)} style={[styles.check, styles.purpose]} accessibilityRole="checkbox" accessibilityState={{ checked: purpose }}>
          <MaterialCommunityIcons name={purpose ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.warning} />
          <Text style={[styles.t, { flex: 1, fontWeight: "700" }]}>{legal ? "Estou ciente de que o advogado não garante resultado e de que as reuniões por vídeo pedidas por mim custam R$ 150,00 cada." : "Estou ciente de que a consulta serve só para emitir o laudo para o INSS. Não é acompanhamento médico: não haverá tratamento, remédios nem receitas."}</Text>
        </Pressable>
        <PrimaryButton testID="medchat-consent-accept" title="Concordo, abrir o chat" disabled={!agree || !purpose} onPress={consent} />
        {err ? <Text style={styles.err}>{err}</Text> : null}
      </ScrollView>
    );
  }

  return (
    <View style={{ flex: 1 }} testID="medchat">
      {d.active ? (
        <View style={styles.banner} testID="medchat-banner">
          <MaterialCommunityIcons name="information-outline" size={20} color={colors.muted} />
          <Text style={styles.bannerT} numberOfLines={4}>{legal ? (d.role === "paciente" ? ((d as any).awaiting_lawyer ? "O chat abre assim que a equipe designar o seu advogado. Atendimento conforme o Provimento 205/2021 da OAB." : "Texto, áudio ou documentos. Se precisar, o advogado pede uma reunião gratuita. Atendimento conforme o Provimento 205/2021 da OAB.") : "Chat permanente com o cliente. Áudios do cliente chegam transcritos.") : d.role === "paciente" ? `Consulta por texto ou áudio (sem vídeo).${d.deadline_at ? ` O médico responde até ${hhmm(d.deadline_at)} (2 dias úteis).` : ""}` : `Prazo para concluir: ${d.deadline_at ? hhmm(d.deadline_at) : "2 dias úteis"}. O paciente pode mandar texto, áudio (chega transcrito), fotos e exames.`}</Text>
        </View>
      ) : null}
      <ScrollView ref={scroll} contentContainerStyle={styles.list} testID="medchat-list">
        {!d.messages.length ? <Text style={styles.empty} testID="medchat-empty">{legal && d.role === "paciente" && (d as any).awaiting_lawyer ? "Ainda não há mensagens. Avisaremos quando o advogado for designado." : legal && d.role === "paciente" ? "Escreva, grave um áudio ou envie um documento (foto ou PDF) para o seu advogado." : d.role === "paciente" ? "Escreva para o médico: conte o que sente, desde quando e quais tratamentos faz. Você também pode enviar exames e fotos." : "Nenhuma mensagem ainda."}</Text> : null}
        {d.messages.map((m) => {
          const me = m.sender === mine;
          const sys = m.sender === "sistema";
          return (
            <View key={m.msg_id} style={[styles.bubble, me ? styles.me : sys ? styles.sys : styles.other]} testID={`medchat-msg-${m.msg_id}`}>
              {!me && !sys ? <Text style={styles.who}>{m.sender === "medico" ? m.sender_name || (legal ? "Advogado" : "Médico") : m.sender_name || (legal ? "Cliente" : "Paciente")}</Text> : null}
              <Text style={[sys ? styles.sysT : styles.t, me && { color: colors.onBrandPrimary }]}>{m.text}</Text>
              {m.doc_id ? (
                <Pressable onPress={() => openFile(m)} style={styles.file} accessibilityRole="link" testID={`medchat-file-${m.msg_id}`}>
                  <MaterialCommunityIcons name={m.content_type?.startsWith("image/") ? "image" : m.content_type?.startsWith("audio/") ? "play-circle" : "file-pdf-box"} size={24} color={colors.brandPrimary} />
                  <Text style={[styles.small, { flex: 1, color: colors.onSurface }]} numberOfLines={1}>{m.filename || "Abrir arquivo"}</Text>
                </Pressable>
              ) : null}
              <Text style={[styles.time, me && { color: colors.onBrandPrimary }]}>{hhmm(m.created_at)}</Text>
            </View>
          );
        })}
      </ScrollView>
      {err ? <Text style={[styles.err, { paddingHorizontal: spacing.md }]} testID="medchat-error">{err}</Text> : null}
      {d.can_send ? (
        <View style={styles.bar}>
          {d.role === "paciente" || legal ? (
            <View style={styles.attach}>
              <Pressable testID="medchat-audio" onPress={toggleAudio} disabled={busy} style={[styles.attachBtn, rec.isRecording && styles.recOn]} accessibilityLabel={rec.isRecording ? "Parar e enviar o áudio" : "Gravar áudio"}>
                <MaterialCommunityIcons name={rec.isRecording ? "stop-circle" : "microphone"} size={24} color={rec.isRecording ? colors.onBrandPrimary : colors.brandPrimary} />
                <Text style={[styles.small, rec.isRecording && { color: colors.onBrandPrimary }]}>{rec.isRecording ? `Enviar ${Math.round((rec.durationMillis || 0) / 1000)}s` : "Áudio"}</Text>
              </Pressable>
              {legal && d.role !== "paciente" ? null : <>
              <Pressable testID="medchat-camera" onPress={() => pickPhoto(true)} style={styles.attachBtn} accessibilityLabel="Tirar foto"><MaterialCommunityIcons name="camera" size={24} color={colors.brandPrimary} />{legal ? null : <Text style={styles.small}>Foto</Text>}</Pressable>
              <Pressable testID="medchat-gallery" onPress={() => pickPhoto(false)} style={styles.attachBtn} accessibilityLabel="Enviar imagem da galeria"><MaterialCommunityIcons name="image-multiple" size={24} color={colors.brandPrimary} />{legal ? null : <Text style={styles.small}>Galeria</Text>}</Pressable>
              <Pressable testID="medchat-pdf" onPress={pickPdf} style={styles.attachBtn} accessibilityLabel={legal ? "Enviar documento em PDF" : "Enviar exame em PDF"}><MaterialCommunityIcons name="file-upload" size={24} color={colors.brandPrimary} /><Text style={styles.small}>{legal ? "PDF" : "Exame"}</Text></Pressable>
              </>}
            </View>
          ) : null}
          {askReq ? (
            <View style={styles.reqBox} testID="medchat-req-chooser">
              <Text style={styles.reqH}>Este documento é qual dos pedidos do advogado?</Text>
              {reqs.map((r) => (
                <Pressable key={r.req_id} testID={`medchat-req-${r.req_id}`} onPress={() => doUpload(askReq.file, askReq.kind, r.req_id)} style={styles.reqBtn} accessibilityRole="button">
                  <MaterialCommunityIcons name="file-check" size={20} color={colors.brandPrimary} />
                  <Text style={styles.reqT}>{r.doc}</Text>
                </Pressable>
              ))}
              <Pressable testID="medchat-req-other" onPress={() => doUpload(askReq.file, askReq.kind, "outro")} style={styles.reqBtn} accessibilityRole="button">
                <MaterialCommunityIcons name="file-plus" size={20} color={colors.muted} />
                <Text style={styles.reqT}>Outro documento</Text>
              </Pressable>
              <Pressable testID="medchat-req-cancel" onPress={() => setAskReq(null)} style={styles.reqCancel}><Text style={styles.small}>Cancelar envio</Text></Pressable>
            </View>
          ) : null}
          {micDenied ? (
            <Pressable testID="medchat-mic-settings" onPress={() => Linking.openSettings()} style={styles.file}>
              <MaterialCommunityIcons name="microphone-off" size={22} color={colors.error} />
              <Text style={[styles.small, { color: colors.onSurface, flex: 1 }]}>Para mandar áudio, libere o microfone. Toque para abrir os Ajustes.</Text>
            </Pressable>
          ) : null}
          <View style={styles.row}>
            <TextInput testID="medchat-input" style={styles.input} value={text} onChangeText={setText} placeholder="Escreva a mensagem" placeholderTextColor={colors.muted} multiline maxLength={4000} />
            <Pressable testID="medchat-send" onPress={send} disabled={busy || !text.trim()} style={[styles.send, (busy || !text.trim()) && { opacity: 0.5 }]} accessibilityLabel="Enviar mensagem">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <MaterialCommunityIcons name="send" size={26} color={colors.onBrandPrimary} />}
            </Pressable>
          </View>
        </View>
      ) : (
        <Text style={styles.closed} testID="medchat-closed">{d.role === "equipe" ? "Visualização da equipe (somente leitura)." : (d as any).awaiting_lawyer ? "Aguardando o advogado escolhido aceitar o seu pedido. Você será avisado assim que o chat estiver ativo." : legal ? "Plano Jurídico encerrado. A conversa fica guardada." : "Atendimento encerrado com o envio do laudo. A conversa fica guardada como prontuário."}</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  reqBox: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  reqH: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  reqBtn: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface },
  reqT: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  reqCancel: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: spacing.lg },
  consent: { padding: spacing.md, gap: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 27 },
  sysT: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22, textAlign: "center" },
  small: { fontSize: 14, color: colors.brandPrimary, fontWeight: "700" },
  purpose: { padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  check: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56 },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  list: { paddingHorizontal: spacing.md, paddingVertical: spacing.lg, gap: spacing.md },
  empty: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", padding: spacing.lg },
  bubble: { maxWidth: "84%", paddingHorizontal: spacing.md, paddingVertical: 12, borderRadius: radius.lg, gap: 6 },
  me: { alignSelf: "flex-end", backgroundColor: colors.brandPrimary },
  other: { alignSelf: "flex-start", backgroundColor: colors.surfaceSecondary },
  sys: { alignSelf: "center", maxWidth: "92%", backgroundColor: "transparent", borderWidth: 1, borderColor: colors.border },
  who: { fontSize: 14, fontWeight: "800", color: colors.brandPrimary },
  time: { fontSize: 12, color: colors.muted, alignSelf: "flex-end", opacity: 0.85 },
  file: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44, padding: spacing.xs, borderRadius: radius.md, backgroundColor: colors.surface },
  bar: { borderTopWidth: 1, borderColor: colors.border, padding: spacing.sm, gap: spacing.xs, backgroundColor: colors.surface },
  attach: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap", justifyContent: "flex-start" },
  recOn: { backgroundColor: colors.error, borderColor: colors.error },
  banner: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderBottomWidth: 1, borderColor: colors.border },
  bannerT: { flex: 1, fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  attachBtn: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: 10, borderRadius: 999, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "flex-end", gap: spacing.sm },
  input: { flex: 1, minWidth: 0, minHeight: 52, maxHeight: 140, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  send: { width: 56, height: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  closed: { padding: spacing.md, fontSize: fontSize.sm, color: colors.muted, textAlign: "center", borderTopWidth: 1, borderColor: colors.border },
});
