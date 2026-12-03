import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

/** Marca nos PDFs: nome sempre; logo e cor só com a taxa de marca própria ativa. */
export function BrandCard({ officeId, owner }: { officeId: string; owner: boolean }) {
  const h = { headers: { "X-Office-Id": officeId } };
  const [m, setM] = useState<any>(null);
  const [cor, setCor] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api<any>("/office/marca", h).then((r) => { setM(r); setCor(r.cor || ""); }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [officeId]);

  const salvarCor = async () => {
    if (!/^#[0-9A-Fa-f]{6}$/.test(cor)) { setMsg("Use a cor no formato #1F5FD6."); return; }
    try { await api("/office/marca", { method: "POST", body: JSON.stringify({ cor }), ...h }); setMsg("Cor salva."); load(); } catch { setMsg("Não foi possível salvar."); }
  };
  const enviarLogo = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["image/png", "image/jpeg"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(true); setMsg(null);
    try {
      const a = r.assets[0];
      const res = await uploadForm(`${API_URL}/api/office/marca/logo`, { files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "image/png" } },
        headers: { Authorization: `Bearer ${await getToken()}`, "X-Office-Id": officeId } });
      setMsg(res.ok ? "Logo enviada." : "Logo inválida (PNG ou JPG até 3 MB).");
      load();
    } catch { setMsg("Não foi possível enviar a logo."); } finally { setBusy(false); }
  };

  if (!m) return null;
  return (
    <View style={s.card} testID="brand-card">
      <Text style={s.h}>Marca nos PDFs</Text>
      <Text style={s.small}>O nome “{m.nome}” sai sempre no cabeçalho.{m.ativa ? " Marca própria ativa: logo e cor também saem." : " Logo e cor saem com a taxa de marca própria (R$ 149 por mês)."}</Text>
      {owner && m.ativa ? (<>
        <View style={s.row}>
          <TextInput testID="brand-color" style={[s.input, { flex: 1, minWidth: 140 }]} value={cor} onChangeText={setCor} placeholder="#1F5FD6" autoCapitalize="none" placeholderTextColor={colors.muted} />
          <Pressable testID="brand-color-save" style={s.outline} onPress={salvarCor}><Text style={s.outlineT}>Salvar cor</Text></Pressable>
        </View>
        <Pressable testID="brand-logo" style={s.outline} disabled={busy} onPress={enviarLogo}>
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>{m.tem_logo ? "Trocar logo" : "Enviar logo"}</Text>}
        </Pressable>
      </>) : null}
      {msg ? <Text testID="brand-msg" style={s.small}>{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, alignItems: "center" },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  outline: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
