import { useCallback, useState } from "react";
import { FlatList, Image, Pressable, StyleSheet, Text, View, ActivityIndicator } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Thread = { lawyer_id: string; lawyer_name: string; lawyer_photo: string; last_message: string; last_at: string };

export default function Messages() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<Thread[]>([]);
  const [loading, setLoading] = useState(true);

  useFocusEffect(useCallback(() => {
    setLoading(true);
    api<Thread[]>("/chat").then(setRows).catch(() => {}).finally(() => setLoading(false));
  }, []));

  return (
    <View style={styles.root}>
      <View style={[styles.header, { paddingTop: insets.top + spacing.md }]}>
        <Text style={styles.title}>Mensagens</Text>
        <Text style={styles.sub}>Conversas com seus advogados</Text>
      </View>
      {loading ? (
        <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>
      ) : rows.length === 0 ? (
        <View style={styles.center} testID="messages-empty">
          <MaterialCommunityIcons name="message-outline" size={72} color={colors.muted} />
          <Text style={styles.emptyTitle}>Nenhuma mensagem ainda</Text>
          <Text style={styles.emptySub}>Escolha um advogado na aba Advogados para conversar.</Text>
          <Pressable testID="messages-go-lawyers" style={styles.emptyBtn} onPress={() => router.push("/(tabs)/lawyers")}>
            <Text style={styles.emptyBtnText}>Ver advogados</Text>
          </Pressable>
        </View>
      ) : (
        <FlatList
          data={rows}
          keyExtractor={(i) => i.lawyer_id}
          contentContainerStyle={{ padding: spacing.md, gap: spacing.sm }}
          renderItem={({ item }) => (
            <Pressable testID={`thread-${item.lawyer_id}`} style={styles.card} onPress={() => router.push(`/chat/${item.lawyer_id}`)}>
              <Image source={{ uri: item.lawyer_photo }} style={styles.photo} />
              <View style={{ flex: 1 }}>
                <Text style={styles.name}>{item.lawyer_name}</Text>
                <Text style={styles.last} numberOfLines={2}>{item.last_message}</Text>
              </View>
            </Pressable>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  header: { paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  title: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.base, color: colors.muted },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: spacing.lg, gap: spacing.sm },
  emptyTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  emptySub: { fontSize: fontSize.base, color: colors.muted, textAlign: "center" },
  emptyBtn: { marginTop: spacing.md, backgroundColor: colors.brandPrimary, borderRadius: radius.md, minHeight: 64, paddingHorizontal: spacing.xl, justifyContent: "center" },
  emptyBtnText: { color: colors.onBrandPrimary, fontSize: fontSize.lg, fontWeight: "700" },
  card: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, minHeight: 84 },
  photo: { width: 60, height: 60, borderRadius: 30, backgroundColor: colors.border },
  name: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  last: { fontSize: fontSize.sm, color: colors.muted },
});
