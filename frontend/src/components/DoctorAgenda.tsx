import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "./PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const DAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
type Row = { on: boolean; start: string; end: string };

/** Agenda própria do médico: dias da semana e horário de atendimento (consultas de 30 minutos). */
export function DoctorAgenda() {
  const [rows, setRows] = useState<Row[]>(DAYS.map(() => ({ on: false, start: "08:00", end: "12:00" })));
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    api<{ availability: { weekday: number; start: string; end: string }[] }>("/doctor/availability").then((r) => {
      setRows(DAYS.map((_, i) => { const a = r.availability.find((x) => x.weekday === i); return a ? { on: true, start: a.start, end: a.end } : { on: false, start: "08:00", end: "12:00" }; }));
    }).catch(() => {});
  }, []);

  const upd = (i: number, p: Partial<Row>) => setRows((rs) => rs.map((r, k) => (k === i ? { ...r, ...p } : r)));
  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      await api("/doctor/availability", { method: "PUT", body: JSON.stringify({ availability: rows.map((r, i) => ({ weekday: i, ...r })).filter((r) => r.on).map(({ weekday, start, end }) => ({ weekday, start, end })) }) });
      setMsg({ ok: true, text: "Agenda salva. Os clientes já podem escolher esses horários." });
    } catch (e: any) { setMsg({ ok: false, text: e?.message === "horario_sobreposto" ? "Há horários repetidos no mesmo dia." : "Confira os horários (formato 08:00, e o fim depois do início)." }); } finally { setBusy(false); }
  };

  return (
    <View style={styles.box} testID="doctor-agenda">
      <Text style={styles.h}>Minha agenda de atendimento</Text>
      <Text style={styles.t}>Marque os dias e o horário em que você atende. Cada consulta tem 30 minutos.</Text>
      {DAYS.map((d, i) => (
        <View key={d} style={styles.row}>
          <Pressable testID={`agenda-day-${i}`} onPress={() => upd(i, { on: !rows[i].on })} style={styles.day} accessibilityRole="checkbox" accessibilityState={{ checked: rows[i].on }}>
            <MaterialCommunityIcons name={rows[i].on ? "checkbox-marked" : "checkbox-blank-outline"} size={28} color={colors.brandPrimary} />
            <Text style={styles.dayT}>{d}</Text>
          </Pressable>
          {rows[i].on ? (
            <View style={styles.times}>
              <TextInput testID={`agenda-start-${i}`} style={styles.input} value={rows[i].start} onChangeText={(v) => upd(i, { start: v })} placeholder="08:00" keyboardType="numbers-and-punctuation" maxLength={5} />
              <Text style={styles.t}>às</Text>
              <TextInput testID={`agenda-end-${i}`} style={styles.input} value={rows[i].end} onChangeText={(v) => upd(i, { end: v })} placeholder="12:00" keyboardType="numbers-and-punctuation" maxLength={5} />
            </View>
          ) : null}
        </View>
      ))}
      {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.brandPrimary : colors.error }]} testID="agenda-msg">{msg.text}</Text> : null}
      <PrimaryButton testID="agenda-save" title="Salvar agenda" loading={busy} onPress={save} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  row: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 6, minHeight: 52 },
  day: { flexDirection: "row", alignItems: "center", gap: 4, flexGrow: 1, minWidth: 120, minHeight: 48 },
  times: { flexDirection: "row", alignItems: "center", gap: 6 },
  dayT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { width: 68, minHeight: 48, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, textAlign: "center", fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  msg: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
