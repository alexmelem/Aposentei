import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Item = { key: string; name: string; ok: boolean; detail: string };
type Health = { items: Item[]; ok: boolean; checked_at: string };

/** Quadro verde/vermelho com o estado de cada integração, testado ao vivo. */
export function IntegrationHealth() {
  const [h, setH] = useState<Health | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(false);
  const load = useCallback(async () => {
    setLoading(true); setErr(false);
    try { setH(await api<Health>("/admin/integrations/health")); } catch { setErr(true); } finally { setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const bad = h ? h.items.filter((i) => !i.ok).length : 0;
  return (
    <View style={styles.box} testID="integration-health">
      <View style={styles.head}>
        <Text style={styles.h}>Estado das integrações</Text>
        <Pressable onPress={load} disabled={loading} style={styles.refresh} accessibilityRole="button" testID="integration-health-refresh">
          {loading ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="refresh" size={24} color={colors.brandPrimary} />}
          <Text style={styles.refreshT}>Testar de novo</Text>
        </Pressable>
      </View>
      {err ? <Text style={[styles.d, { color: colors.error }]}>Não foi possível testar agora. Tente de novo.</Text> : null}
      {h ? (
        <Text style={[styles.sum, { color: bad ? colors.error : colors.success }]} testID="integration-health-summary">
          {bad ? `${bad} integração(ões) precisa(m) de atenção` : "Todas as integrações estão funcionando"}
        </Text>
      ) : !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      <View style={styles.grid}>
        {h?.items.map((i) => (
          <View key={i.key} style={[styles.card, { borderColor: i.ok ? colors.success : colors.error }]} testID={`integration-${i.key}`}>
            <MaterialCommunityIcons name={i.ok ? "check-circle" : "alert-circle"} size={28} color={i.ok ? colors.success : colors.error} />
            <View style={{ flex: 1 }}>
              <Text style={styles.n}>{i.name}</Text>
              <Text style={[styles.st, { color: i.ok ? colors.success : colors.error }]}>{i.ok ? "Funcionando" : "Precisa de atenção"}</Text>
              <Text style={styles.d}>{i.detail}</Text>
              {i.key === "email" ? <TeamEmail onSaved={load} /> : null}
            </View>
          </View>
        ))}
      </View>
    </View>
  );
}

/** Campo para trocar o e-mail da equipe (avisos de novos cadastros, pedidos, exclusões e reuniões). */
function TeamEmail({ onSaved }: { onSaved: () => void }) {
  const [v, setV] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useFocusEffect(useCallback(() => {
    api<any>("/admin/config").then((c) => { setV(c?.notify_email || ""); setLoaded(true); }).catch(() => setLoaded(true));
  }, []));
  const save = async () => {
    const e = v.trim();
    if (e && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e)) { setMsg({ ok: false, t: "Digite um e-mail válido." }); return; }
    setBusy(true); setMsg(null);
    try { await api("/admin/config", { method: "PUT", body: JSON.stringify({ notify_email: e }) }); setMsg({ ok: true, t: "E-mail da equipe salvo." }); onSaved(); }
    catch { setMsg({ ok: false, t: "Não foi possível salvar. Tente de novo." }); } finally { setBusy(false); }
  };
  if (!loaded) return <ActivityIndicator color={colors.brandPrimary} />;
  return (
    <View style={{ gap: spacing.xs, marginTop: spacing.xs }}>
      <Text style={styles.d}>E-mail da equipe (recebe avisos de novos cadastros e pedidos):</Text>
      <TextInput testID="team-email-input" value={v} onChangeText={setV} placeholder="equipe@seudominio.com.br" placeholderTextColor={colors.muted}
        autoCapitalize="none" keyboardType="email-address" autoCorrect={false} style={styles.input} />
      <Pressable onPress={save} disabled={busy} style={styles.save} accessibilityRole="button" testID="team-email-save">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={styles.saveT}>Salvar e-mail da equipe</Text>}
      </Pressable>
      {msg ? <Text style={[styles.d, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="team-email-msg">{msg.t}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  input: { minHeight: 48, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  save: { minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  saveT: { color: colors.onBrandPrimary, fontSize: fontSize.base, fontWeight: "800" },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.sm, flexWrap: "wrap" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  refresh: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm },
  refreshT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  sum: { fontSize: fontSize.base, fontWeight: "800" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  card: { flexGrow: 1, flexBasis: 300, flexDirection: "row", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, backgroundColor: colors.surfaceSecondary },
  n: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  st: { fontSize: fontSize.sm, fontWeight: "800" },
  d: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
});
