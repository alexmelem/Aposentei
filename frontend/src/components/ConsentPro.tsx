import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "./PrimaryButton";

/** Consentimento usuário–profissional: aceite eletrônico com data, hora e IP (sem foto). Pedido só quando o cliente quer contato. */
export function ConsentPro({ onDone }: { onDone: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [agree, setAgree] = useState(false);
  const [loadErr, setLoadErr] = useState(false);
  const load = useCallback(() => { setLoadErr(false); api<any>("/consent/pro").then((r) => (r.accepted ? onDone() : setText(r.text))).catch(() => setLoadErr(true)); }, [onDone]);
  useEffect(load, [load]);
  const sign = async () => {
    setMsg(null);
    if (!agree) return setMsg("Marque a caixa \"Li e concordo\" para continuar.");
    setBusy(true);
    try { await api("/consent/pro", { method: "POST", body: JSON.stringify({ accepted: true }) }); onDone(); }
    catch { setMsg("Não foi possível assinar agora. Tente de novo."); } finally { setBusy(false); }
  };
  if (loadErr) return <View style={styles.card}><Text style={styles.err}>Não foi possível carregar o termo.</Text><PrimaryButton testID="consent-pro-retry" title="Tentar de novo" variant="outline" onPress={load} /></View>;
  if (!text) return null;
  return (
    <View style={styles.card} testID="consent-pro">
      <Text style={styles.h}>Antes do contato: termo de consentimento</Text>
      <Text style={styles.t}>{text}</Text>
      <Text style={styles.small}>A data, a hora e o IP do seu aceite ficam registrados.</Text>
      <Pressable testID="consent-pro-check" onPress={() => { setAgree(!agree); setMsg(null); }} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
        <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
        <Text style={[styles.t, { flex: 1, fontWeight: "700" }]}>Li e concordo com o termo, inclusive com a contratação eletrônica e o título executivo.</Text>
      </Pressable>
      {msg ? <Text style={styles.err} testID="consent-pro-msg">{msg}</Text> : null}
      <PrimaryButton testID="consent-pro-sign" title="Assinar o termo" loading={busy} disabled={!agree} onPress={sign} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  check: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
});
