import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";

type P = { kind: "lawyer" | "doctor"; id: string; name: string; email: string; phone?: string; registro?: string; specialty?: string; city?: string; crm_check?: any };

/** Profissionais que se cadastraram sozinhos e esperam a aprovação da equipe para aparecer no diretório e no mural. */
export function PendingPros() {
  const [rows, setRows] = useState<P[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const load = useCallback(() => { api<P[]>("/admin/pros/pending").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(load);
  const act = async (p: P, a: "aprovar" | "recusar") => { setBusy(p.id + a); try { await api(`/admin/pros/${p.kind}/${p.id}/${a}`, { method: "POST" }); load(); } catch {} finally { setBusy(null); } };
  if (!rows?.length) return null;
  return (
    <View style={styles.wrap} testID="pending-pros">
      <Text style={styles.h}>Profissionais para aprovar ({rows.length})</Text>
      {rows.map((p) => (
        <View key={p.id} style={styles.card} testID={`pending-pro-${p.id}`}>
          <Text style={styles.b}>{p.name} · {p.kind === "lawyer" ? "Advogado" : "Médico"}</Text>
          <Text style={styles.t}>{p.registro} {p.specialty ? `· ${p.specialty}` : ""} {p.city ? `· ${p.city}` : ""}</Text>
          <Text style={styles.t}>{p.email} · {p.phone}</Text>
          {p.crm_check?.status ? <Text style={styles.t}>Conferência do CRM: {String(p.crm_check.status)}</Text> : null}
          <View style={{ flexDirection: "row", gap: spacing.sm }}>
            <View style={{ flex: 1 }}><PrimaryButton testID={`pending-pro-ok-${p.id}`} title="Aprovar" loading={busy === p.id + "aprovar"} onPress={() => act(p, "aprovar")} /></View>
            <View style={{ flex: 1 }}><PrimaryButton testID={`pending-pro-no-${p.id}`} title="Recusar" variant="outline" loading={busy === p.id + "recusar"} onPress={() => act(p, "recusar")} /></View>
          </View>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, marginBottom: spacing.md },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, color: colors.muted },
});
