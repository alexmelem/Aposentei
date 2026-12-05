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
  const [nome, setNome] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api<any>("/office/marca", h).then((r) => { setM(r); setCor(r.cor || ""); setNome(r.nome || ""); }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [officeId]);

  const salvarCor = async (c: string = cor) => {
    if (!/^#[0-9A-Fa-f]{6}$/.test(c)) { setMsg("Use a cor no formato #8B3A2E."); return; }
    try { await api("/office/marca", { method: "POST", body: JSON.stringify({ cor: c }), ...h }); setCor(c); setMsg("Cor salva."); load(); }
    catch (e: any) { let t = "Não foi possível salvar."; try { t = JSON.parse(String(e?.message)).texto || t; } catch {} setMsg(t); setCor(m?.cor || ""); }
  };
  const valida = /^#[0-9A-Fa-f]{6}$/.test(cor);
  const salvarNome = async () => {
    if ((nome.match(/\p{L}/gu) || []).length < 3) { setMsg("O nome precisa de pelo menos 3 letras."); return; }
    try { await api("/office/marca", { method: "POST", body: JSON.stringify({ nome: nome.trim() }), ...h }); setMsg("Nome do escritório corrigido."); load(); }
    catch (e: any) { let t = "Não foi possível salvar o nome."; try { t = JSON.parse(String(e?.message)).texto || t; } catch {} setMsg(t); }
  };
  const enviarLogo = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["image/png", "image/jpeg"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    setBusy(true); setMsg(null);
    try {
      const a = r.assets[0];
      const res = await uploadForm(`${API_URL}/api/office/marca/logo`, { files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "image/png" } },
        headers: { Authorization: `Bearer ${await getToken()}`, "X-Office-Id": officeId } });
      const j = res.ok ? await res.json().catch(() => ({})) : null;
      setMsg(res.ok ? (j?.cores_sugeridas?.length ? "Logo enviada. Confira o nome do escritório e escolha uma das cores sugeridas, tiradas do seu logo." : "Logo enviada.") : "Logo inválida (PNG ou JPG até 3 MB).");
      load();
    } catch { setMsg("Não foi possível enviar a logo."); } finally { setBusy(false); }
  };

  if (!m) return null;
  return (
    <View style={s.card} testID="brand-card">
      <Text style={s.h}>Marca nos PDFs e no Word</Text>
      <Text style={s.small}>O nome “{m.nome}” sai sempre no cabeçalho.{m.ativa ? " Marca própria ativa: logo e cor também saem." : " Logo e cor saem com a taxa de marca própria (R$ 149 por mês)."}</Text>
      {owner && m.ativa ? (<>
        <View style={{ gap: spacing.xs }} testID="brand-nome-box">
          <Text style={s.small}>Nome do escritório no cabeçalho (corrija se precisar):</Text>
          <View style={s.row}>
            <TextInput testID="brand-nome" style={[s.input, { flex: 1, minWidth: 180 }]} value={nome} onChangeText={setNome} maxLength={120} placeholder="Nome do escritório" placeholderTextColor={colors.muted} />
            <Pressable testID="brand-nome-save" style={[s.outline, nome.trim() === (m.nome || "") && { opacity: 0.4 }]} onPress={salvarNome} disabled={nome.trim() === (m.nome || "")}><Text style={s.outlineT}>Salvar nome</Text></Pressable>
          </View>
        </View>
        {m.cores_sugeridas?.length ? (
          <View style={{ gap: spacing.xs }} testID="brand-sugestoes">
            <Text style={s.small}>Cores sugeridas pelo seu logo (toque para usar):</Text>
            <View style={s.row}>
              {m.cores_sugeridas.map((c: string) => (
                <Pressable key={c} testID={`brand-sugestao-${c.slice(1)}`} onPress={() => salvarCor(c)} accessibilityRole="button" accessibilityLabel={`Usar a cor ${c}`}
                  style={[s.swatch, { backgroundColor: c }, m.cor === c && s.swatchOn]}>
                  {m.cor === c ? <Text style={s.swatchT}>✓</Text> : null}
                </Pressable>
              ))}
            </View>
          </View>
        ) : null}
        {valida ? (
          <View style={[s.preview, { borderTopColor: cor }]} testID="brand-preview">
            <Text style={[s.prevT, { color: cor }]}>{nome || m.nome}</Text>
            <Text style={s.small}>Assim o cabeçalho sai nos PDFs e no Word.</Text>
          </View>
        ) : null}
        <View style={s.row}>
          <TextInput testID="brand-color" style={[s.input, { flex: 1, minWidth: 140 }]} value={cor} onChangeText={setCor} placeholder="#8B3A2E" autoCapitalize="none" placeholderTextColor={colors.muted} />
          <Pressable testID="brand-color-save" style={s.outline} onPress={() => salvarCor()}><Text style={s.outlineT}>Salvar cor</Text></Pressable>
        </View>
        <Pressable testID="brand-logo" style={s.outline} disabled={busy} onPress={enviarLogo}>
          {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.outlineT}>{m.tem_logo ? "Trocar logo" : "Enviar logo"}</Text>}
        </Pressable>
      </>) : null}
      {msg ? <Text testID="brand-msg" style={[s.small, { color: /^(Cor salva|Logo enviada|Nome do escritório corrigido)/.test(msg) ? colors.success : colors.error }]}>{msg}</Text> : null}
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
  swatch: { width: 48, height: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  swatchOn: { borderColor: colors.onSurface, borderWidth: 3 },
  swatchT: { color: "#FFFFFF", fontWeight: "800", fontSize: fontSize.base },
  preview: { borderTopWidth: 4, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: 4 },
  prevT: { fontSize: fontSize.lg, fontWeight: "800" },
  outlineT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
