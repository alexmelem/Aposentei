import { useCallback, useState } from "react";
import { ActivityIndicator, FlatList, Linking, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { fmtDate } from "@/src/utils/format";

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
              <PrimaryButton testID="appointments-go-lawyers" title="Agendar reunião" onPress={() => router.push("/help")} />
            </View>
          }
          renderItem={({ item }) => (
            <View style={styles.card} testID={`appointment-${item.appointment_id}`}>
              <Text style={styles.name}>{item.lawyer_name}</Text>
              <Text style={styles.date}>{fmtDate(item.scheduled_at)}</Text>
              <Text style={styles.status}>{item.status === "aguardando_advogado" ? "Nossa equipe vai escolher o advogado e te avisar" : item.status === "cancelado" ? "Cancelada" : "Confirmada"}</Text>
              {item.meet_link ? <PrimaryButton testID={`appointment-meet-${item.appointment_id}`} title="Entrar na reunião" onPress={() => Linking.openURL(item.meet_link)}
                icon={<MaterialCommunityIcons name="video" size={24} color="#FFFFFF" />} /> : <Text style={styles.status}>O link do Google Meet será enviado antes da reunião.</Text>}
              {item.status !== "cancelado" && item.status !== "concluido" && new Date(item.scheduled_at) > new Date() ? (
                <PrimaryButton testID={`appointment-reschedule-${item.appointment_id}`} title="Remarcar" variant="outline" onPress={() => router.push({ pathname: "/help", params: { reschedule: item.appointment_id } })}
                  icon={<MaterialCommunityIcons name="calendar-edit" size={24} color={colors.brandPrimary} />} />
              ) : null}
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
  status: { fontSize: fontSize.sm, color: colors.muted },
});
