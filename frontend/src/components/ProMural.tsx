import { useCallback, useState } from "react";
import { Linking, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

type Post = { post_id: string; text: string; client_first: string; city?: string; status: string; target_id?: string | null; created_at: string; contact?: { name?: string; whatsapp_url?: string | null; email?: string } };

/** Mural do profissional: pedidos de contato dos clientes da sua área. Aceitar libera o atendimento. */
export function ProMural({ kind }: { kind: "lawyer" | "doctor" }) {
  const [rows, setRows] = useState<Post[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [st, setSt] = useState<{ em_analise: boolean; recusado: boolean } | null>(null);
  const load = useCallback(() => { api<any>("/pro/status").then(setSt).catch(() => {}); api<Post[]>("/pro/mural").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(load);
  const accept = async (id: string) => {
    setBusy(id); setMsg(null);
    try { await api(`/pro/mural/${id}/accept`, { method: "POST" }); setMsg(kind === "lawyer" ? "Contato aceito. O cliente já aparece em Meus clientes." : "Contato aceito. O paciente foi avisado para contratar a consulta."); load(); }
    catch (e: any) { setMsg(String(e?.message || "").includes("ja_tem_advogado") ? "Este cliente já tem outro advogado responsável." : "Este pedido não está mais disponível."); load(); }
    finally { setBusy(null); }
  };
  const open = (rows || []).filter((r) => r.status === "aberto");
  return (
    <View style={styles.wrap} testID="pro-mural">
      <Text style={styles.h}>Mural de pedidos ({open.length})</Text>
      {st?.em_analise ? <Text style={styles.warn} testID="pro-em-analise">Seu cadastro está em análise pela equipe. Você aparece no diretório e no mural assim que for aprovado.</Text> : null}
      {st?.recusado ? <Text style={styles.warn} testID="pro-recusado">Seu cadastro não foi aprovado. Fale com a equipe pelo suporte do app.</Text> : null}
      {msg ? <Text style={styles.ok} testID="pro-mural-msg">{msg}</Text> : null}
      {rows && !open.length ? <Text style={styles.small}>Nenhum pedido aberto agora.</Text> : null}
      {open.map((p) => (
        <View key={p.post_id} style={styles.card} testID={`pro-mural-${p.post_id}`}>
          <Text style={styles.b}>{p.client_first}{p.city ? ` · ${p.city}` : ""}{p.target_id ? " · pediu você" : ""}</Text>
          <Text style={styles.t}>{p.text}</Text>
          <Text style={styles.small}>{new Date(p.created_at).toLocaleDateString("pt-BR")}</Text>
          <PrimaryButton testID={`pro-mural-accept-${p.post_id}`} title="Aceitar contato" loading={busy === p.post_id} disabled={!!busy} onPress={() => accept(p.post_id)} />
        </View>
      ))}
      {(rows || []).filter((r) => r.status === "aceito").map((p) => (
        <View key={p.post_id} style={styles.card} testID={`pro-mural-accepted-${p.post_id}`}>
          <Text style={styles.b}>Aceito: {p.contact?.name || p.client_first}</Text>
          <Text style={styles.t}>{p.text}</Text>
          {p.contact?.whatsapp_url ? <PrimaryButton testID={`pro-mural-wa-${p.post_id}`} title="Chamar no WhatsApp" variant="secondary" onPress={() => Linking.openURL(p.contact!.whatsapp_url!)} /> : null}
          {p.contact?.email ? <Text style={styles.small}>{p.contact.email}</Text> : null}
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  warn: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "700", lineHeight: 24, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
});
