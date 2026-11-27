import { useCallback, useEffect, useState } from "react";
import { Image, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

type St = { configured: boolean; connected: boolean; qr: string | null };

/** Sincronizar o WhatsApp por QR code: os links e lembretes das reuniões saem por este número. Profissional pode ligar o próprio número. */
export function WhatsAppSync({ pro = false }: { pro?: boolean }) {
  const [st, setSt] = useState<St | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [id, setId] = useState("");
  const [tk, setTk] = useState("");
  const load = useCallback(() => { setErr(null); api<St>("/whatsapp/qr").then(setSt).catch(() => setErr("Não foi possível falar com o WhatsApp agora.")); }, []);
  useEffect(load, [load]);
  useEffect(() => { if (!st?.qr) return; const t = setInterval(load, 20000); return () => clearInterval(t); }, [st?.qr, load]);
  const save = async () => { try { await api("/whatsapp/instance", { method: "PUT", body: JSON.stringify({ instance_id: id.trim(), instance_token: tk.trim() }) }); load(); } catch { setErr("Dados da instância inválidos."); } };
  return (
    <View style={styles.card} testID="whatsapp-sync">
      <Text style={styles.h}>WhatsApp para links e lembretes</Text>
      {st?.connected ? <Text style={styles.ok} testID="whatsapp-connected">WhatsApp conectado. Links e lembretes saem por este número.</Text> : null}
      {st?.qr ? (<>
        <Text style={styles.small}>No celular: WhatsApp &gt; Aparelhos conectados &gt; Conectar aparelho, e escaneie:</Text>
        <Image source={{ uri: st.qr }} style={styles.qr} testID="whatsapp-qr" />
      </>) : null}
      {st && !st.configured ? (pro ? (<>
        <Text style={styles.small}>Para enviar pelo seu próprio número, informe os dados da sua instância Z-API. Sem isso, as mensagens saem pelo WhatsApp da equipe, quando conectado; até lá, ficam na fila.</Text>
        <TextInput testID="whatsapp-instance-id" style={styles.input} value={id} onChangeText={setId} autoCapitalize="none" placeholder="ID da instância" placeholderTextColor={colors.muted} />
        <TextInput testID="whatsapp-instance-token" style={styles.input} value={tk} onChangeText={setTk} autoCapitalize="none" placeholder="Token da instância" placeholderTextColor={colors.muted} />
        <PrimaryButton testID="whatsapp-save" title="Conectar meu WhatsApp" variant="outline" onPress={save} />
      </>) : <Text style={styles.small}>O WhatsApp da equipe ainda não foi configurado.</Text>) : null}
      {err ? <Text style={styles.err} testID="whatsapp-error">{err}</Text> : null}
      {pro && err ? (<>
        <TextInput testID="whatsapp-instance-id2" style={styles.input} value={id} onChangeText={setId} autoCapitalize="none" placeholder="ID da instância (corrigir)" placeholderTextColor={colors.muted} />
        <TextInput testID="whatsapp-instance-token2" style={styles.input} value={tk} onChangeText={setTk} autoCapitalize="none" placeholder="Token da instância (corrigir)" placeholderTextColor={colors.muted} />
        <PrimaryButton testID="whatsapp-fix" title="Salvar novos dados" variant="outline" onPress={save} />
      </>) : null}
      <PrimaryButton testID="whatsapp-refresh" title="Atualizar" variant="outline" onPress={load} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
  qr: { width: 240, height: 240, alignSelf: "center" },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
});
