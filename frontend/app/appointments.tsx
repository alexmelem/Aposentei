import { useCallback, useState } from "react";
import { ActivityIndicator, FlatList, Linking, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export default function Appointments() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  useFocusEffect(useCallback(() => { api<any[]>("/appointments").then(setRows).catch(() => {}).finally(() => setLoading(false)); }, []));

  return (
    <View style={styles.root}>
      <ScreenHeader title="Minhas reuniões" />
      {loading ? <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View> : (
        <FlatList
          data={rows}
          keyExtractor={(r) => r.appointment_id}
          contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl, flexGrow: 1 }}
          ListEmptyComponent={
            <View style={styles.center} testID="appointments-empty">
              <MaterialCommunityIcons name="calendar-blank" size={72} color={colors.muted} />
              <Text style={styles.empty}>Nenhuma reunião marcada</Text>
              <PrimaryButton testID="appointments-go-lawyers" title="Escolher advogado" onPress={() => router.push("/(tabs)/lawyers")} />
            </View>
          }
          renderItem={({ item }) => (
            <View style={styles.card} testID={`appointment-${item.appointment_id}`}>
              <Text style={styles.name}>{item.lawyer_name}</Text>
              <Text style={styles.date}>{new Date(item.scheduled_at).toLocaleString("pt-BR", { weekday: "long", day: "2-digit", month: "long", hour: "2-digit", minute: "2-digit" })}</Text>
              <PrimaryButton testID={`appointment-meet-${item.appointment_id}`} title="Entrar no Google Meet" onPress={() => Linking.openURL(item.meet_link)}
                icon={<MaterialCommunityIcons name="video" size={24} color="#FFFFFF" />} />
            </View>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center", gap: spacing.md, padding: spacing.lg },
  empty: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  date: { fontSize: fontSize.base, color: colors.onSurface, textTransform: "capitalize" },
});
