import { SwitchProfile } from "@/src/components/SwitchProfile";
import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { ProMural } from "@/src/components/ProMural";
import { ProSessions } from "@/src/components/ProSessions";

type Client = { user_id: string; name?: string; active: boolean; unread: number; last_msg_at?: string | null; drive_url?: string | null };

/** Página do advogado: clientes ativos e inativos, chat com cada um e o financeiro. */
export default function LawyerHome() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signOut } = useAuth();
  const [rows, setRows] = useState<Client[] | null>(null);
  const [seg, setSeg] = useState<"ativos" | "inativos">("ativos");
  const [loading, setLoading] = useState(false);
  const load = useCallback(async () => { setLoading(true); try { setRows(await api<Client[]>("/lawyer/clients")); } catch { setRows([]); } finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const list = (rows || []).filter((r) => (seg === "ativos") === r.active);
  return (
    <View style={styles.root}>
      <ScreenHeader title="Meus clientes" noBack />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}>
        <PrimaryButton testID="lawyer-finance" title="Meu financeiro" variant="outline" onPress={() => router.push("/lawyer/finance" as any)}
          icon={<MaterialCommunityIcons name="cash-multiple" size={24} color={colors.brandPrimary} />} />
        <ProMural kind="lawyer" />
        <ProSessions />
        <View style={styles.segRow}>
          {(["ativos", "inativos"] as const).map((k) => (
            <Pressable key={k} testID={`lawyer-seg-${k}`} onPress={() => setSeg(k)} style={[styles.seg, seg === k && styles.segOn]} accessibilityRole="tab" accessibilityState={{ selected: seg === k }}>
              <Text style={[styles.segT, seg === k && { color: colors.onBrandPrimary }]}>{k === "ativos" ? "Ativos" : "Inativos"} ({(rows || []).filter((r) => (k === "ativos") === r.active).length})</Text>
            </Pressable>
          ))}
        </View>
        {!rows ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : !list.length ? <Text style={styles.t} testID="lawyer-empty">{seg === "ativos" ? "Nenhum cliente ativo agora. Aceite pedidos no mural acima." : "Nenhum cliente inativo."}</Text> : list.map((c) => (
          <View key={c.user_id} style={styles.card} testID={`lawyer-client-${c.user_id}`}>
            <Text style={styles.h}>{c.name || "Cliente"}</Text>
            {c.last_msg_at ? <Text style={styles.t}>Última mensagem: {new Date(c.last_msg_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" })}</Text> : null}
            <PrimaryButton testID={`lawyer-open-${c.user_id}`} title={c.active ? `Abrir chat${c.unread ? ` (${c.unread} nova${c.unread > 1 ? "s" : ""})` : ""}` : "Ver conversa"}
              onPress={() => router.push(`/lawyer/chat/${c.user_id}` as any)} icon={<MaterialCommunityIcons name="chat-processing" size={24} color={colors.onBrandPrimary} />} />
            {c.drive_url ? <PrimaryButton testID={`lawyer-drive-${c.user_id}`} title="Pasta no Google Drive" variant="outline" onPress={() => Linking.openURL(c.drive_url!)}
              icon={<MaterialCommunityIcons name="google-drive" size={24} color={colors.brandPrimary} />} /> : null}
          </View>
        ))}
        <SwitchProfile />
        <PrimaryButton testID="lawyer-logout" title="Sair" variant="outline" onPress={signOut} />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  segRow: { flexDirection: "row", gap: spacing.sm },
  seg: { flex: 1, minHeight: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
});
