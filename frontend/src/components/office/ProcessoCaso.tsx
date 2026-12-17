import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const erroTxt = (e: any) => { try { return JSON.parse(e.message).texto || "Não foi possível salvar agora."; } catch { return "Não foi possível salvar agora."; } };

/** Número do processo do caso: mostra e edita. Com ele, as publicações do diário (DJEN) se ligam sozinhas a este cliente e caso. */
export function ProcessoCaso({ caseId, processo, headers, onSalvo }: { caseId: string; processo?: string; headers?: any; onSalvo?: () => void }) {
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState(processo || "");
  const [atual, setAtual] = useState(processo || "");
  useEffect(() => { setAtual(processo || ""); }, [processo]);  // lista recarregada: mostra o número salvo
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const salvar = async () => {
    setBusy(true); setErro("");
    try {
      const r = await api<any>(`/office/cases/${caseId}/processo`, { ...(headers || {}), method: "PUT", body: JSON.stringify({ processo: v.trim() }) });
      setAtual(r.processo); setEdit(false); onSalvo?.();
    } catch (e) { setErro(erroTxt(e)); } finally { setBusy(false); }
  };
  if (!edit) return (
    <Pressable onPress={() => { setV(atual); setEdit(true); }} style={s.linha} accessibilityRole="button" testID={`caso-${caseId}-processo`}
      accessibilityLabel={atual ? `Processo ${atual}. Editar` : "Informar o número do processo"}>
      <MaterialCommunityIcons name="scale-balance" size={18} color={colors.brandPrimary} />
      <Text style={[s.t, !atual && { color: colors.muted }]} numberOfLines={1}>{atual ? `Processo ${atual}` : "Informar o número do processo"}</Text>
      <MaterialCommunityIcons name="pencil-outline" size={18} color={colors.brandPrimary} />
    </Pressable>
  );
  return (
    <View style={{ gap: spacing.xs }} testID={`caso-${caseId}-processo-form`}>
      <TextInput testID={`caso-${caseId}-processo-input`} value={v} onChangeText={setV} placeholder="0010423-88.2024.5.02.0001" placeholderTextColor={colors.muted}
        keyboardType="numbers-and-punctuation" style={s.input} autoFocus />
      <Text style={s.p}>Com o número, as publicações do diário se ligam sozinhas a este caso.</Text>
      <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Pressable testID={`caso-${caseId}-processo-salvar`} onPress={salvar} disabled={busy} style={[s.cta, { flex: 1 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>Salvar</Text>}
        </Pressable>
        <Pressable testID={`caso-${caseId}-processo-cancelar`} onPress={() => { setEdit(false); setErro(""); }} style={[s.btn, { flex: 1 }]} accessibilityRole="button"><Text style={s.btnT}>Cancelar</Text></Pressable>
      </View>
      {erro ? <Text style={s.erro}>{erro}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 44, alignSelf: "flex-start", maxWidth: "100%" },
  t: { flexShrink: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  erro: { fontSize: fontSize.sm, color: colors.error },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  cta: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  btn: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  btnT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
});
