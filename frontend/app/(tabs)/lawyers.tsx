import { useCallback, useState } from "react";
import { FlatList, Image, Pressable, StyleSheet, Text, View, ActivityIndicator } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Lawyer = { lawyer_id: string; name: string; specialty: string; oab: string; rating: number; reviews_count: number; photo_url: string; bio: string };

export default function Lawyers() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<Lawyer[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try { setRows(await api<Lawyer[]>("/lawyers")); } catch {} finally { setLoading(false); }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <View style={styles.root}>
      <View style={[styles.header, { paddingTop: insets.top + spacing.md }]}>
        <MaterialCommunityIcons name="scale-balance" size={32} color={colors.brandPrimary} />
        <Text style={styles.title}>Meu advogado</Text>
        <Text style={styles.sub}>{rows.length ? "Advogado responsável pelo seu caso" : "A equipe ainda vai designar o advogado do seu caso."}</Text>
      </View>
      {loading ? (
        <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>
      ) : (
        <FlatList
          data={rows}
          keyExtractor={(i) => i.lawyer_id}
          contentContainerStyle={{ padding: spacing.md, paddingBottom: spacing.xxl, gap: spacing.md }}
          renderItem={({ item }) => (
            <Pressable testID={`lawyer-${item.lawyer_id}`} style={styles.card} onPress={() => router.push(`/lawyers/${item.lawyer_id}`)}>
              <Image source={{ uri: item.photo_url }} style={styles.photo} />
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={styles.name}>{item.name}</Text>
                <Text style={styles.specialty}>{item.specialty}</Text>
                <View style={styles.ratingRow}>
                  <MaterialCommunityIcons name="star" size={18} color={colors.warning} />
                  <Text style={styles.rating}>{item.rating.toFixed(1)}</Text>
                  <Text style={styles.reviews}>({item.reviews_count})</Text>
                </View>
              </View>
              <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
            </Pressable>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  header: { paddingHorizontal: spacing.md, paddingBottom: spacing.md, gap: 4 },
  title: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.base, color: colors.muted },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  photo: { width: 72, height: 72, borderRadius: 36, backgroundColor: colors.border },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  specialty: { fontSize: fontSize.sm, color: colors.muted },
  ratingRow: { flexDirection: "row", alignItems: "center", gap: 4 },
  rating: { fontWeight: "700", color: colors.onSurface },
  reviews: { color: colors.muted },
});
