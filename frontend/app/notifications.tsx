import { useCallback, useState } from "react";
import { FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ListenButton } from "@/src/components/ListenButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { fmtDate } from "@/src/utils/format";

export default function Notifications() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<any[]>([]);
  const [kase, setKase] = useState<any>(null);
  useFocusEffect(useCallback(() => {
    api<any[]>("/notifications").then((r) => { setRows(r); api("/notifications/read-all", { method: "POST" }).catch(() => {}); }).catch(() => {});
    api("/case").then(setKase).catch(() => {});
  }, []));

  return (
    <View style={styles.root}>
      <ScreenHeader title="Andamento e avisos" />
      <FlatList
        data={rows}
        keyExtractor={(n) => n.notification_id}
        contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl, flexGrow: 1 }}
        ListHeaderComponent={
          <View style={styles.case} testID="case-card">
            <Text style={styles.caseLabel}>Situação do seu pedido</Text>
            <Text style={styles.caseStatus} testID="case-status">{kase?.status_label || "Ainda em preparação"}</Text>
            {kase?.protocolo ? <Text style={styles.caseSub}>Protocolo: {kase.protocolo}</Text> : null}
            <Text style={styles.caseSub}>Você recebe um resumo toda semana, aqui e por e-mail.</Text>
            {kase?.status_label ? <ListenButton text={`Situação do seu pedido: ${kase.status_label}`} testID="case-listen" /> : null}
          </View>
        }
        ListEmptyComponent={<Text style={styles.empty} testID="notifications-empty">Nenhum aviso ainda.</Text>}
        renderItem={({ item }) => (
          <Pressable disabled style={[styles.item, !item.read && styles.unread]} testID={`notification-${item.notification_id}`}>
            <MaterialCommunityIcons name={item.kind === "plans" ? "hand-heart" : item.kind === "weekly" ? "calendar-week" : item.kind === "granted" ? "party-popper" : item.kind === "billing" ? "cash-multiple" : item.kind === "nudge" ? "star-circle" : "bell-ring"} size={28} color={colors.brandPrimary} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.title}>{item.title}</Text>
              <Text style={styles.body}>{item.body}</Text>
              {item.url ? (
                <Pressable onPress={() => router.push(item.url)} style={styles.btn} accessibilityRole="button" testID={`notification-btn-${item.notification_id}`}>
                  <Text style={styles.btnTxt}>{item.botao || "Abrir"}</Text>
                </Pressable>
              ) : null}
              <Text style={styles.date}>{fmtDate(item.created_at)}</Text>
            </View>
          </Pressable>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  case: { padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandPrimary, gap: 6, marginBottom: spacing.sm, alignItems: "flex-start" },
  caseLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "600" },
  caseStatus: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  caseSub: { color: colors.onBrandPrimary, fontSize: fontSize.sm },
  empty: { textAlign: "center", color: colors.muted, fontSize: fontSize.base, marginTop: spacing.lg },
  item: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  unread: { borderWidth: 2, borderColor: colors.brandSecondary },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  btn: { alignSelf: "flex-start", minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, marginTop: spacing.xs },
  btnTxt: { color: colors.onBrandPrimary, fontSize: fontSize.base, fontWeight: "800" },
  date: { fontSize: fontSize.sm, color: colors.muted, textTransform: "capitalize" },
});
