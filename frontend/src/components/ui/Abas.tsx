import { ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Aba<T> = { valor: T; titulo: string; testID?: string };

/** Abas principais do topo (modelo): pílulas do mesmo tamanho em uma linha, contorno azul; a escolhida fica preenchida. */
export function AbasTopo<T extends string>({ abas, valor, onEscolher, extra }: { abas: Aba<T>[]; valor: T | undefined; onEscolher: (v: T) => void; extra?: ReactNode }) {
  return (
    <View style={[s.linha, abas.length > 4 && { flexWrap: "wrap" }]} accessibilityRole="tablist">
      {abas.map((a) => {
        const on = a.valor === valor;
        return (
          <Pressable key={a.valor} testID={a.testID} onPress={() => onEscolher(a.valor)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}
            style={[s.pil, abas.length > 4 ? { flexBasis: "30%", flexGrow: 1 } : { flexGrow: a.titulo.length + 4, flexBasis: 0 }, on && s.pilOn]}>
            <Text style={[s.pilT, on && s.on]} numberOfLines={2}>{a.titulo}</Text>
          </Pressable>
        );
      })}
      {extra}
    </View>
  );
}

/** Subabas (modelo "Documentos | Dados do cliente"): controle segmentado com contorno único. */
export function Segmentado<T extends string>({ abas, valor, onEscolher, testID }: { abas: Aba<T>[]; valor: T | undefined; onEscolher: (v: T) => void; testID?: string }) {
  return (
    <View style={s.seg} accessibilityRole="tablist" testID={testID}>
      {abas.map((a, i) => {
        const on = a.valor === valor;
        return (
          <Pressable key={a.valor} testID={a.testID} onPress={() => onEscolher(a.valor)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on}
            style={[s.segI, { flexGrow: a.titulo.length + 4 }, i > 0 && s.segSep, on && s.pilOn]}>
            <Text style={[s.pilT, s.segT, on && s.on]} numberOfLines={2}>{a.titulo}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  linha: { flexDirection: "row", gap: spacing.xs },
  pil: { minHeight: 48, alignItems: "center", justifyContent: "center", paddingHorizontal: 4, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  pilOn: { backgroundColor: colors.brandPrimary },
  pilT: { fontSize: 14, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },  // a largura segue o tamanho do nome: tudo cabe numa linha
  on: { color: colors.onBrandPrimary },
  seg: { flexDirection: "row", borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, overflow: "hidden", backgroundColor: colors.surface },
  segI: { flexBasis: 0, minHeight: 52, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 },
  segT: { fontSize: 16 },
  segSep: { borderLeftWidth: 1.5, borderLeftColor: colors.brandPrimary },
});
