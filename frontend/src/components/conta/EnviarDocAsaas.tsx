import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

/** Envio de um documento pedido pelo Asaas na verificação da Conta Digital (vai direto para o Asaas pelo backend). */
export function EnviarDocAsaas({ grupo, onEnviado }: { grupo: string; onEnviado: (conta: any) => void }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const enviar = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/jpeg", "image/png"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy(true); setMsg(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/office/conta-digital/documentos/${encodeURIComponent(grupo)}`, { files: { file: { uri: a.uri, name: a.name || "documento.pdf", mimeType: a.mimeType || "application/pdf" } }, headers: { Authorization: `Bearer ${t || ""}` } });
      const j: any = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(j?.detail?.texto || "Não foi possível enviar. Tente de novo.");
      setMsg({ ok: true, t: "Enviado ao Asaas. A análise costuma levar até 2 dias úteis." });
      onEnviado(j);
    } catch (e: any) { setMsg({ ok: false, t: e?.message || "Não foi possível enviar." }); } finally { setBusy(false); }
  };
  return (
    <View style={{ gap: 4 }}>
      <Pressable onPress={enviar} disabled={busy} style={[s.bt, busy && { opacity: 0.6 }]} testID={`cd-doc-enviar-${grupo}`} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Enviar arquivo</Text>}
      </Pressable>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  bt: { alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  p: { fontSize: fontSize.sm, lineHeight: 20 },
});
