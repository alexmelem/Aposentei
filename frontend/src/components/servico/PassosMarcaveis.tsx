import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import * as Clipboard from "expo-clipboard";

type Passo = { titulo: string; texto?: string; extra?: string };

/** Passo a passo de aplicação que o cliente marca como feito; mostra quanto falta para pedir o benefício. */
export function PassosMarcaveis({ refId, passos, titulo, url, testID }: { refId?: string; passos: Passo[]; titulo: string; url: string; testID: string }) {
  const [feitos, setFeitos] = useState<number[]>([]);
  const [aberto, setAberto] = useState(false);
  useEffect(() => {
    if (!refId) return;
    api<any>(`/passos/${encodeURIComponent(refId)}`).then((r) => setFeitos(r.feitos || [])).catch(() => {});
  }, [refId]);
  const total = passos.length;
  const ok = feitos.filter((i) => i < total).length;
  const falta = total - ok;
  const marcar = (i: number) => {
    const novo = feitos.includes(i) ? feitos.filter((x) => x !== i) : [...feitos, i];
    setFeitos(novo);
    if (refId) api(`/passos/${encodeURIComponent(refId)}`, { method: "PUT", body: JSON.stringify({ feitos: novo, total, titulo, url }) }).catch(() => {});
  };
  if (!total) return null;
  return (
    <View style={s.box} testID={testID}>
      <Pressable testID={`${testID}-toggle`} onPress={() => setAberto(!aberto)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <Text style={[s.h, { flex: 1 }]}>Passo a passo de aplicação</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
      </Pressable>
      <View style={s.barra}><View style={[s.cheia, { width: `${Math.round((ok / total) * 100)}%` }]} /></View>
      <Text style={[s.prog, !falta && { color: colors.success }]} testID={`${testID}-progresso`}>
        {falta ? `${ok} de ${total} feitos · falta${falta > 1 ? "m" : ""} ${falta} para pedir o benefício` : "Tudo feito: você está pronto para pedir o benefício."}
      </Text>
      {aberto ? passos.map((p, i) => {
        const on = feitos.includes(i);
        return (
          <Pressable key={i} testID={`${testID}-passo-${i}`} onPress={() => marcar(i)} accessibilityRole="checkbox" accessibilityState={{ checked: on }}
            accessibilityLabel={`Passo ${i + 1}: ${p.titulo}`} style={({ pressed }) => [s.passo, pressed && { opacity: 0.8 }]}>
            <View style={[s.num, on && { backgroundColor: colors.success }]}>
              {on ? <MaterialCommunityIcons name="check" size={18} color={colors.onBrandPrimary} /> : <Text style={s.numT}>{i + 1}</Text>}
            </View>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={[s.t, on && s.riscado]}>{p.titulo}</Text>
              {p.texto ? <Text style={s.small} selectable>{p.texto}</Text> : null}
              {p.titulo === "Pedido pronto" && p.texto ? (
                <Pressable testID={`${testID}-copiar-${i}`} onPress={() => Clipboard.setStringAsync((p.texto.match(/"([^"]+)"/) || [])[1] || p.texto)} hitSlop={6} accessibilityRole="button" style={s.copiar}>
                  <MaterialCommunityIcons name="content-copy" size={18} color={colors.brandPrimary} /><Text style={s.copiarT}>Copiar pedido</Text>
                </Pressable>
              ) : null}
              {p.extra ? <Text style={s.small}>{p.extra}</Text> : null}
            </View>
          </Pressable>
        );
      }) : null}
      <Text style={s.small}>{aberto ? "Toque em um passo para marcar como feito." : "Toque no título para ver os passos."}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  copiar: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  copiarT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  barra: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  cheia: { height: 8, backgroundColor: colors.success },
  prog: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  passo: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 44, paddingVertical: 4 },
  num: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  riscado: { textDecorationLine: "line-through", color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
});
