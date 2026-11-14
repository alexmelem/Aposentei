import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Day = { date: string; label: string; slots: { start: string; label: string }[] };
export type PickedSlot = { start: string; label: string } | null;

/** Mostra só dias úteis (sem feriados), das 9h às 18h, e horários livres. */
export function SlotPicker({ value, onChange, reloadKey }: { value: PickedSlot; onChange: (s: PickedSlot) => void; reloadKey?: number }) {
  const [days, setDays] = useState<Day[]>([]);
  const [day, setDay] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try { setDays(await api<Day[]>("/slots")); } catch { setDays([]); } finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); onChange(null); }, [load, reloadKey]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) return <ActivityIndicator size="large" color={colors.brandPrimary} />;
  if (!days.length) return <Text style={styles.empty} testID="slots-empty">Sem horários livres nos próximos dias.</Text>;
  const d = days[Math.min(day, days.length - 1)];

  return (
    <View style={{ gap: spacing.sm }}>
      <Text style={styles.label}>1. Escolha o dia</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm, paddingRight: spacing.md }}>
        {days.map((x, i) => {
          const [w, dm] = x.label.split(", ");
          const on = i === day;
          return (
            <Pressable key={x.date} testID={`slot-day-${i}`} onPress={() => { setDay(i); onChange(null); }} style={[styles.dayChip, on && styles.on]}>
              <Text style={[styles.dayWeek, on && styles.onText]}>{w}</Text>
              <Text style={[styles.dayNum, on && styles.onText]}>{dm}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      <Text style={styles.label}>2. Escolha o horário</Text>
      <View style={styles.grid}>
        {d.slots.map((s) => {
          const on = value?.start === s.start;
          return (
            <Pressable key={s.start} testID={`slot-hour-${s.label.slice(0, 2)}`} onPress={() => onChange({ start: s.start, label: `${d.label} às ${s.label}` })} style={[styles.hour, on && styles.on]}>
              <Text style={[styles.hourText, on && styles.onText]}>{s.label}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  empty: { fontSize: fontSize.base, color: colors.muted },
  dayChip: { width: 96, height: 76, flexShrink: 0, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  dayWeek: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  dayNum: { fontSize: fontSize.lg, color: colors.onSurface, fontWeight: "800" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  hour: { width: "31%", height: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  hourText: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  on: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  onText: { color: colors.onBrandPrimary },
});
