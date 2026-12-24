import { useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Percentual da plataforma (split) em cada cobrança nova da Conta Digital dos escritórios. */
export function TaxaContaDigital() {
  const [d, setD] = useState<any>(null);
  const [v, setV] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => { api<any>("/admin/baas").then((x) => { setD(x); setV(String(x.taxa_pct).replace(".", ",")); }).catch(() => setD(null)); }, []);
  if (!d) return null;
  const salvar = async () => {
    const n = Number(v.replace(",", "."));
    if (!v.trim() || !Number.isFinite(n) || n < 0 || n > 20) return setMsg({ ok: false, t: "Use um percentual de 0 a 20." });
    setBusy(true); setMsg(null);
    try { const x = await api<any>("/admin/baas", { method: "PUT", body: JSON.stringify({ taxa_pct: n }) }); setD(x); setV(String(x.taxa_pct).replace(".", ",")); setMsg({ ok: true, t: "Taxa salva. Vale para as próximas cobranças." }); }
    catch (e: any) { setMsg({ ok: false, t: /422/.test(String(e?.message)) || /less_than|greater/.test(String(e?.message)) ? "Use um percentual de 0 a 20." : "Não foi possível salvar agora. Tente de novo." }); } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="admin-baas-taxa">
      <Text style={s.t}>Taxa da plataforma na Conta Digital</Text>
      <Text style={s.p}>Percentual de cada cobrança paga que vai para a conta da plataforma. Cobranças já emitidas não mudam. {d.contas} conta(s) aberta(s), {d.aprovadas} aprovada(s).</Text>
      <View style={s.row}>
        <TextInput testID="admin-baas-taxa-input" value={v} onChangeText={setV} keyboardType="decimal-pad" style={s.in} accessibilityLabel="Percentual da plataforma" />
        <Text style={s.t}>%</Text>
        <View style={{ flex: 1 }}><PrimaryButton testID="admin-baas-taxa-salvar" title="Salvar taxa" loading={busy} onPress={salvar} /></View>
      </View>
      {msg ? <Text style={{ color: msg.ok ? colors.success : colors.error, fontWeight: "700" }} testID="admin-baas-taxa-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  in: { width: 90, minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
});
