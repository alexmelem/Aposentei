import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Row = { user_id: string; name?: string; email?: string; lawyer_name?: string; needs_lawyer: boolean; late?: boolean; active: boolean; last?: string; at?: string; count: number };

/** Equipe: todas as conversas do chat jurídico (cliente ↔ advogado), com quem ainda precisa de advogado no topo. */
export function LegalChatsPanel({ bottom }: { bottom: number }) {
  const router = useRouter();
  const [rows, setRows] = useState<Row[] | null>(null);
  const load = useCallback(async () => { try { setRows(await api<Row[]>("/admin/legal-chats")); } catch { setRows([]); } }, []);
  useEffect(() => { load(); }, [load]);
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brandPrimary} />} testID="admin-legal-chats">
      {!rows ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={styles.t}>Nenhum cliente no Plano Jurídico ainda.</Text> : rows.map((r) => (
        <Pressable key={r.user_id} testID={`admin-legal-row-${r.user_id}`} onPress={() => router.push((r.needs_lawyer ? `/admin/client/${r.user_id}` : `/admin/legal-chat/${r.user_id}`) as any)}
          style={[styles.row, (r.needs_lawyer || r.late) && { borderColor: r.late ? colors.error : colors.warning }]}>
          <Text style={styles.b}>{r.name || r.email || "Cliente"}{!r.active ? "  • inativo" : ""}</Text>
          <Text style={[styles.small, r.needs_lawyer && { color: colors.warning, fontWeight: "800" }]}>{r.needs_lawyer ? "Sem advogado — toque para designar" : `Advogado: ${r.lawyer_name || "-"} · ${r.count} mensagem(ns)`}</Text>
          {r.late ? <Text style={[styles.small, { color: colors.error, fontWeight: "800" }]} testID={`admin-legal-late-${r.user_id}`}>Advogado sem responder há mais de 1 dia</Text> : null}
          {r.last ? <Text style={styles.small} numberOfLines={2}>{r.last}</Text> : null}
        </Pressable>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  row: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, minHeight: 56 },
});
