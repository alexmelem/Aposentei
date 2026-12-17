import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Ficha do cliente: o escritório marca os documentos que o cliente deve enviar; ele recebe aviso no app. */
export function PedidoDocs({ cid }: { cid: string }) {
  const [d, setD] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [nota, setNota] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<any>(`/office/clients/${cid}/pedido-docs`).then((r) => { setD(r); setSel(r.pedidos.map((p: any) => p.kind)); setNota(r.nota || ""); }).catch(() => setD(false)); }, [cid]);
  useEffect(() => { load(); }, [load]);
  if (d === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!d || !d.vinculado) return null;  // só depois que o cliente aceita o convite
  const tog = (k: string) => setSel((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]));
  const salvar = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api<any>(`/office/clients/${cid}/pedido-docs`, { method: "PUT", body: JSON.stringify({ kinds: sel, nota }) }); setD(r); setMsg({ ok: true, t: sel.length ? "Pedido enviado. O cliente recebeu um aviso no app." : "Pedido de documentos limpo." }); }
    catch { setMsg({ ok: false, t: "Não foi possível enviar o pedido agora." }); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="pedido-docs-app">
      <View style={s.row}><MaterialCommunityIcons name="file-send-outline" size={24} color={colors.brandPrimary} /><Text style={s.t}>Documentos no app do cliente</Text></View>
      {d.pedidos.length ? (
        <View style={{ gap: 4 }} testID="pedido-docs-situacao">
          {d.pedidos.map((p: any) => (
            <View key={p.kind} style={s.row}><MaterialCommunityIcons name={p.enviado ? "check-circle" : "clock-outline"} size={20} color={p.enviado ? colors.success : colors.warning} /><Text style={s.p}>{p.label} · {p.enviado ? "enviado" : "aguardando"}</Text></View>
          ))}
        </View>
      ) : null}
      <Text style={s.p}>Marque o que o cliente deve enviar:</Text>
      <View style={s.chips}>
        {d.opcoes.map((o: any) => { const on = sel.includes(o.kind); return (
          <Pressable key={o.kind} testID={`pedido-doc-${o.kind}`} onPress={() => tog(o.kind)} style={[s.chip, on && s.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }} aria-checked={on}>
            <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{o.label}</Text>
          </Pressable>); })}
      </View>
      <TextInput testID="pedido-docs-nota" value={nota} onChangeText={setNota} maxLength={300} placeholder="Recado ao cliente (opcional)" placeholderTextColor={colors.muted} style={s.input} />
      <Pressable testID="pedido-docs-enviar" onPress={salvar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Pedir ao cliente</Text>}
      </Pressable>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="pedido-docs-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { flex: 1, fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { maxWidth: "100%", minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { flexShrink: 1, fontSize: fontSize.sm, color: colors.onSurface },
  input: { minHeight: 48, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
