import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type SpecialWork = { has: boolean; professions: string[]; other?: string };

// Profissões e ambientes que mais dão tempo especial (linguagem simples).
export const SPECIAL_JOBS = [
  "Motorista de ônibus ou caminhão", "Vigilante ou segurança armado", "Hospital, enfermagem ou laboratório", "Eletricista", "Soldador, metalúrgico ou fundição",
  "Fábrica com muito barulho", "Produtos químicos, tinta ou combustível", "Mina, pedreira ou construção pesada", "Frigorífico, calor ou frio forte", "Tratorista ou máquinas pesadas",
];

/** Uma pergunta só (Sim/Não); se Sim, o cliente marca a profissão. O CNIS não traz o cargo, por isso perguntamos. */
export function SpecialWorkQuestion({ initial, onDone, busy, testID = "special" }: { initial?: SpecialWork | null; onDone: (v: SpecialWork) => void; busy?: boolean; testID?: string }) {
  const [has, setHas] = useState<boolean | null>(initial ? initial.has : null);
  const [jobs, setJobs] = useState<string[]>(initial?.professions || []);
  const [other, setOther] = useState(initial?.other || "");
  const [err, setErr] = useState(false);

  const answer = (v: boolean) => { setHas(v); setErr(false); if (!v) onDone({ has: false, professions: [], other: "" }); };
  const confirm = () => {
    if (jobs.length === 0 && other.trim().length < 3) return setErr(true);
    onDone({ has: true, professions: jobs, other: other.trim() });
  };

  return (
    <View style={styles.card} testID={`${testID}-question`}>
      <Text style={styles.h}>Você já trabalhou com risco à saúde?</Text>
      <Text style={styles.t}>Por exemplo: muito barulho, calor, produtos químicos, eletricidade, hospital, arma de fogo ou dirigindo ônibus e caminhão.</Text>
      <View style={styles.row}>
        {[{ v: true, l: "Sim" }, { v: false, l: "Não" }].map((o) => (
          <Pressable key={o.l} testID={`${testID}-${o.v ? "yes" : "no"}`} onPress={() => answer(o.v)} style={[styles.opt, has === o.v && styles.optOn]} accessibilityRole="button" accessibilityState={{ selected: has === o.v }}>
            <Text style={[styles.optT, has === o.v && { color: colors.onBrandPrimary }]}>{o.l}</Text>
          </Pressable>
        ))}
      </View>
      {has ? (
        <>
          <Text style={styles.label}>Qual era o trabalho? Toque em um ou mais.</Text>
          <View style={styles.chips}>
            {SPECIAL_JOBS.map((j, i) => {
              const on = jobs.includes(j);
              return (
                <Pressable key={j} testID={`${testID}-job-${i}`} onPress={() => { setErr(false); setJobs((s) => (on ? s.filter((x) => x !== j) : [...s, j])); }} style={[styles.chip, on && styles.chipOn]} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
                  {on ? <MaterialCommunityIcons name="check" size={20} color={colors.onBrandPrimary} /> : null}
                  <Text style={[styles.chipT, on && { color: colors.onBrandPrimary }]}>{j}</Text>
                </Pressable>
              );
            })}
          </View>
          <TextInput testID={`${testID}-other`} style={styles.input} value={other} onChangeText={(v) => { setOther(v); setErr(false); }} placeholder="Outro trabalho (escreva aqui)" placeholderTextColor={colors.muted} />
          {err ? <Text style={styles.err} testID={`${testID}-error`}>Toque em um trabalho ou escreva qual era.</Text> : null}
          <PrimaryButton testID={`${testID}-confirm`} title="Confirmar" onPress={confirm} loading={busy} />
        </>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm },
  opt: { flex: 1, minHeight: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  optOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  optT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, paddingHorizontal: spacing.sm, paddingVertical: 8, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "600", color: colors.onSurface, flexShrink: 1 },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
