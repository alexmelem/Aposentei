import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, radius, spacing } from "@/src/theme";

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const SEM = ["D", "S", "T", "Q", "Q", "S", "S"];
const iso = (a: number, m: number, d: number) => `${a}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

/** Calendário de um mês para escolher a data com um toque (datas passadas ficam bloqueadas). */
export function CalendarioMes({ valor, mes, onMes, onEscolher, minimo }: { valor: string; mes: string; onMes: (m: string) => void; onEscolher: (d: string) => void; minimo?: string }) {
  const a = Number(mes.slice(0, 4)), m = Number(mes.slice(5, 7)) - 1;
  const primeiro = new Date(a, m, 1).getDay(), dias = new Date(a, m + 1, 0).getDate();
  const cel: (number | null)[] = [...Array(primeiro).fill(null), ...Array.from({ length: dias }, (_, i) => i + 1)];
  while (cel.length % 7) cel.push(null);
  const troca = (n: number) => { const d = new Date(a, m + n, 1); onMes(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`); };
  return (
    <View style={s.box} testID="calendario">
      <View style={s.cab}>
        <Pressable onPress={() => troca(-1)} style={s.seta} accessibilityLabel="Mês anterior" testID="calendario-anterior"><MaterialCommunityIcons name="chevron-left" size={30} color={colors.brandPrimary} /></Pressable>
        <Text style={s.mes}>{MESES[m]} de {a}</Text>
        <Pressable onPress={() => troca(1)} style={s.seta} accessibilityLabel="Próximo mês" testID="calendario-proximo"><MaterialCommunityIcons name="chevron-right" size={30} color={colors.brandPrimary} /></Pressable>
      </View>
      <View style={s.linha}>{SEM.map((d, i) => <Text key={i} style={s.sem}>{d}</Text>)}</View>
      {Array.from({ length: cel.length / 7 }, (_, l) => (
        <View key={l} style={s.linha}>
          {cel.slice(l * 7, l * 7 + 7).map((d, i) => {
            if (!d) return <View key={i} style={s.dia} />;
            const v = iso(a, m, d), on = v === valor, off = !!minimo && v < minimo;
            return (
              <Pressable key={i} disabled={off} onPress={() => onEscolher(v)} style={[s.dia, on && s.diaOn]} testID={`calendario-dia-${v}`}
                accessibilityRole="button" accessibilityState={{ selected: on, disabled: off }} accessibilityLabel={`${d} de ${MESES[m]}`}>
                <Text style={[s.diaT, on && { color: colors.onBrandPrimary }, off && { color: colors.border }]}>{d}</Text>
              </Pressable>
            );
          })}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  cab: { flexDirection: "row", alignItems: "center" },
  seta: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  mes: { flex: 1, textAlign: "center", fontSize: 18, fontWeight: "800", color: colors.brandPrimary },
  linha: { flexDirection: "row" },
  sem: { flex: 1, textAlign: "center", fontSize: 16, fontWeight: "700", color: colors.muted },
  dia: { flex: 1, height: 44, alignItems: "center", justifyContent: "center", borderRadius: 22 },
  diaOn: { backgroundColor: colors.brandPrimary },
  diaT: { fontSize: 16, fontWeight: "700", color: colors.onSurface },
});
