import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Prazo do recurso: 30 dias contados da data da carta de negativa (lida da carta ou informada pelo titular). */
export function PrazoRecurso({ pedirData = false, testID = "prazo-recurso" }: { pedirData?: boolean; testID?: string }) {
  const router = useRouter();
  const [p, setP] = useState<any>(undefined);
  const [data, setData] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useFocusEffect(useCallback(() => { api<any>("/prazos/recurso").then((r) => setP(r.prazo)).catch(() => setP(null)); }, []));
  const salvar = async () => {
    const m = data.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    if (!m) { setErr("Use o formato dd/mm/aaaa."); return; }
    try { const r = await api<any>("/prazos/recurso", { method: "POST", body: JSON.stringify({ data_carta: `${m[3]}-${m[2]}-${m[1]}` }) }); setP(r.prazo); setErr(null); }
    catch { setErr("Data inválida."); }
  };
  const mask = (v: string) => { const d = v.replace(/\D/g, "").slice(0, 8); return d.length > 4 ? `${d.slice(0, 2)}/${d.slice(2, 4)}/${d.slice(4)}` : d.length > 2 ? `${d.slice(0, 2)}/${d.slice(2)}` : d; };
  if (p === undefined) return null;
  if (!p) {
    if (!pedirData) return null;
    return (
      <View style={s.card} testID={testID}>
        <Text style={s.t}>Quando chegou a carta de negativa?</Text>
        <Text style={s.small}>O prazo para recorrer é de 30 dias contados da data da carta. Avisamos você antes de vencer.</Text>
        <TextInput testID={`${testID}-data`} value={data} onChangeText={(v) => setData(mask(v))} placeholder="dd/mm/aaaa" placeholderTextColor={colors.muted} keyboardType="number-pad" style={s.input} />
        <Pressable testID={`${testID}-salvar`} onPress={salvar} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Calcular meu prazo</Text></Pressable>
        {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
      </View>
    );
  }
  const cor = p.vencido ? colors.error : p.urgente ? colors.warning : colors.brandPrimary;
  return (
    <Pressable testID={testID} onPress={() => router.push({ pathname: "/servico/[slug]", params: { slug: "recurso-negativa" } } as any)} style={[s.card, { borderColor: cor }]} accessibilityRole="button">
      <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
        <MaterialCommunityIcons name="calendar-alert" size={28} color={cor} />
        <Text style={[s.t, { flex: 1, color: cor }]}>{p.vencido ? "Prazo do recurso encerrado" : `Prazo do recurso: ${p.dias_restantes} dia${p.dias_restantes !== 1 ? "s" : ""}`}</Text>
      </View>
      <Text style={s.small} testID={`${testID}-texto`}>{p.texto}</Text>
      {!p.vencido ? <Text style={[s.small, { fontWeight: "700", color: colors.brandPrimary }]}>Preparar o recurso agora ›</Text> : null}
    </Pressable>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  input: { minHeight: 52, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
