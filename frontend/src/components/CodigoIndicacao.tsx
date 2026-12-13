import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

/** "Tem um código?": código de indicação (desconto e parte para quem indicou) ou código de campanha grátis. */
export function CodigoIndicacao() {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const router = useRouter();
  const enviar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/promo/vincular", { method: "POST", body: JSON.stringify({ code }) });
      setMsg({ ok: true, t: r.pct ? `Código ${r.code} aplicado: ${r.pct}% de desconto nas próximas assinaturas.` : `Código ${r.code} registrado na sua conta.` });
    } catch (e: any) {
      try { await api(`/campanhas/${code}`); router.push({ pathname: "/campanha/[code]", params: { code } } as any); return; } catch {}  // é código de campanha
      setMsg({ ok: false, t: msgErro(e, "Código não encontrado.") });
    } finally { setBusy(false); }
  };
  return (
    <View style={s.card} testID="codigo-indicacao">
      <Text style={s.t}>Tem um código de indicação ou de campanha?</Text>
      <View style={s.row}>
        <TextInput value={code} onChangeText={(v) => { setCode(v.toUpperCase().replace(/[^A-Z0-9]/g, "")); setMsg(null); }} style={s.input} placeholder="Digite o código" placeholderTextColor={colors.muted}
          autoCapitalize="characters" maxLength={20} testID="codigo-indicacao-input" />
        <Pressable onPress={enviar} disabled={busy || code.length < 3} style={[s.btn, (busy || code.length < 3) && { opacity: 0.5 }]} accessibilityRole="button" testID="codigo-indicacao-aplicar">
          {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Aplicar</Text>}
        </Pressable>
      </View>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="codigo-indicacao-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  input: { flex: 1, minWidth: 0, minHeight: 52, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  btn: { minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  p: { fontSize: 15, lineHeight: 21 },
});
