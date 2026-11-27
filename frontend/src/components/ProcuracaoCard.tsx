import { useCallback, useEffect, useState } from "react";
import { Linking, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { PrimaryButton } from "./PrimaryButton";

type P = { proc_id: string; status: "aguardando_assinatura" | "assinada"; lawyer_name?: string; created_at: string; signed_at?: string };

/** Procuração advogado ↔ cliente. Cliente: baixa, assina no gov.br e envia. Advogado (clientId): gera e acompanha. */
export function ProcuracaoCard({ clientId }: { clientId?: string }) {
  const [rows, setRows] = useState<P[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const lawyer = !!clientId;
  const load = useCallback(() => { api<P[]>(`/procuracoes${clientId ? `?client_id=${clientId}` : ""}`).then(setRows).catch(() => setRows([])); }, [clientId]);
  useEffect(load, [load]);
  const open = async (p: P, signed = false) => { const t = await getToken(); Linking.openURL(`${API_URL}/api/procuracoes/${p.proc_id}/pdf?signed=${signed ? 1 : 0}&token=${encodeURIComponent(t || "")}`); };
  const gen = async () => {
    setBusy("gen"); setMsg(null);
    try { await api(`/lawyer/clients/${clientId}/procuracao`, { method: "POST" }); setMsg({ ok: true, t: "Procuração enviada ao cliente para assinar pelo gov.br." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "").includes("sem_cpf") ? "O cliente ainda não informou o CPF." : "Não foi possível gerar a procuração." }); }
    finally { setBusy(null); }
  };
  const send = async (p: P) => {
    setMsg(null);
    const r = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(p.proc_id);
    try {
      const t = await getToken();
      const a = r.assets[0];
      const up = await uploadForm(`${API_URL}/api/procuracoes/${p.proc_id}/assinada`, { files: { file: { uri: a.uri, name: a.name || "procuracao.pdf", mimeType: "application/pdf" } }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (up.ok) { setMsg({ ok: true, t: "Assinatura gov.br conferida. Procuração assinada!" }); load(); return; }
      const j = await up.json().catch(() => ({}));
      const d = String(j.detail || "");
      setMsg({ ok: false, t: d === "sem_assinatura" ? "Esse PDF não tem assinatura. Assine no site do gov.br e envie o arquivo assinado." : d === "assinatura_nao_govbr" ? "A assinatura não é do gov.br. Use o assinador gov.br." : "Não conseguimos conferir a assinatura. Envie o PDF baixado do assinador gov.br." });
    } catch { setMsg({ ok: false, t: "Não foi possível enviar agora." }); } finally { setBusy(null); }
  };
  if (!rows || (!lawyer && !rows.length)) return null;
  return (
    <View style={styles.card} testID="procuracao-card">
      <Text style={styles.h}>Procuração</Text>
      {lawyer ? <PrimaryButton testID="procuracao-gen" title={rows.length ? "Gerar nova procuração" : "Gerar procuração para o cliente"} variant="outline" loading={busy === "gen"} onPress={gen} /> : null}
      {rows.map((p) => (
        <View key={p.proc_id} style={{ gap: spacing.xs }} testID={`procuracao-${p.proc_id}`}>
          <Text style={styles.t}>{p.status === "assinada" ? "Assinada pelo gov.br" : "Aguardando assinatura do cliente"}{p.lawyer_name && !lawyer ? ` · ${p.lawyer_name}` : ""}</Text>
          {!lawyer && p.status !== "assinada" ? (<>
            <Text style={styles.small}>1. Baixe o PDF. 2. Abra o assinador gov.br e assine com a sua conta gov.br (nível prata ou ouro). 3. Envie aqui o PDF assinado.</Text>
            <PrimaryButton testID={`procuracao-download-${p.proc_id}`} title="Baixar procuração" variant="outline" onPress={() => open(p)} />
            <PrimaryButton testID={`procuracao-govbr-${p.proc_id}`} title="Abrir assinador gov.br" variant="outline" onPress={() => Linking.openURL("https://assinador.iti.br")} />
            <PrimaryButton testID={`procuracao-upload-${p.proc_id}`} title="Enviar PDF assinado" loading={busy === p.proc_id} onPress={() => send(p)} />
          </>) : <PrimaryButton testID={`procuracao-open-${p.proc_id}`} title={p.status === "assinada" ? "Ver procuração assinada" : "Ver procuração"} variant="outline" onPress={() => open(p, p.status === "assinada")} />}
        </View>
      ))}
      {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="procuracao-msg">{msg.t}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, margin: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700" },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
});
