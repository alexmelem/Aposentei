import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const WEEK = ["D", "S", "T", "Q", "Q", "S", "S"];
const MONTHS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const key = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

/** Calendário mensal das reuniões agendadas, com marcações por dia. */
export function MeetingsCalendar({ items }: { items: any[] }) {
  const router = useRouter();
  const [month, setMonth] = useState(() => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), 1); });
  const [sel, setSel] = useState<string>(() => key(new Date()));

  const byDay = useMemo(() => {
    const m: Record<string, any[]> = {};
    items.filter((i) => i.scheduled_at && i.status !== "cancelado").forEach((i) => { const k = key(new Date(i.scheduled_at)); (m[k] = m[k] || []).push(i); });
    Object.values(m).forEach((l) => l.sort((a, b) => String(a.scheduled_at).localeCompare(String(b.scheduled_at))));
    return m;
  }, [items]);

  const cells: (Date | null)[] = [];
  const first = month.getDay();
  const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  for (let i = 0; i < first; i++) cells.push(null);
  for (let d = 1; d <= days; d++) cells.push(new Date(month.getFullYear(), month.getMonth(), d));
  while (cells.length % 7) cells.push(null);
  const today = key(new Date());
  const list = byDay[sel] || [];
  const shift = (n: number) => setMonth(new Date(month.getFullYear(), month.getMonth() + n, 1));

  return (
    <View style={styles.wrap} testID="meetings-calendar">
      <View style={styles.head}>
        <Pressable testID="cal-prev" onPress={() => shift(-1)} style={styles.nav} accessibilityLabel="Mês anterior"><MaterialCommunityIcons name="chevron-left" size={30} color={colors.brandPrimary} /></Pressable>
        <Text style={styles.title} testID="cal-month">{MONTHS[month.getMonth()]} {month.getFullYear()}</Text>
        <Pressable testID="cal-next" onPress={() => shift(1)} style={styles.nav} accessibilityLabel="Próximo mês"><MaterialCommunityIcons name="chevron-right" size={30} color={colors.brandPrimary} /></Pressable>
      </View>
      <View style={styles.grid}>
        {WEEK.map((w, i) => <Text key={i} style={styles.week}>{w}</Text>)}
        {cells.map((d, i) => {
          if (!d) return <View key={i} style={styles.cell} />;
          const k = key(d); const n = byDay[k]?.length || 0;
          return (
            <Pressable key={i} testID={`cal-day-${d.getDate()}`} onPress={() => setSel(k)} style={[styles.cell, k === sel && styles.cellSel]}>
              <Text style={[styles.day, k === today && styles.today, k === sel && { color: colors.onBrandPrimary }]}>{d.getDate()}</Text>
              {n ? <View style={[styles.dot, k === sel && { backgroundColor: colors.onBrandPrimary }]}><Text style={[styles.dotText, k === sel && { color: colors.brandPrimary }]}>{n}</Text></View> : null}
            </Pressable>
          );
        })}
      </View>
      <Text style={styles.sub}>{list.length ? `${list.length} reunião(ões) neste dia` : "Nenhuma reunião neste dia"}</Text>
      {list.map((i) => (
        <Pressable key={i.appointment_id} testID={`cal-item-${i.appointment_id}`} style={styles.item} onPress={() => router.push(`/admin/request/${i.appointment_id}`)}>
          <Text style={styles.hour}>{new Date(i.scheduled_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</Text>
          <View style={{ flex: 1 }}>
            <Text style={styles.name}>{i.client?.name || "Cliente"}</Text>
            <Text style={styles.muted}>{i.lawyer_name || "Equipe"}{i.meet_link ? " · Link da reunião ok" : ""}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, marginBottom: spacing.sm },
  head: { flexDirection: "row", alignItems: "center" },
  nav: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  title: { flex: 1, textAlign: "center", fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  grid: { flexDirection: "row", flexWrap: "wrap" },
  week: { width: `${100 / 7}%`, textAlign: "center", fontSize: fontSize.sm, fontWeight: "800", color: colors.muted, paddingVertical: 4 },
  cell: { width: `${100 / 7}%`, height: 52, alignItems: "center", justifyContent: "center", borderRadius: radius.sm },
  cellSel: { backgroundColor: colors.brandPrimary },
  day: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "600" },
  today: { color: colors.brandSecondary, fontWeight: "900" },
  dot: { minWidth: 18, height: 18, borderRadius: 9, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center", marginTop: 2 },
  dotText: { color: colors.onBrandSecondary, fontSize: 11, fontWeight: "800" },
  sub: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.surface },
  hour: { fontSize: fontSize.lg, fontWeight: "900", color: colors.brandPrimary, width: 64 },
  name: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted },
});
