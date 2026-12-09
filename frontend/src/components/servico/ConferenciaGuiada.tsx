import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type ItemConf = { key: string; titulo: string; campos: { rotulo: string; valor: string; set: (v: string) => void; opcoes?: { v: string; r: string }[]; bruto?: string }[] };

/** Depois da leitura do CNIS/carteira: mostra um dado por vez, como veio do documento, para o cliente só confirmar (ou corrigir ali mesmo). */
export function ConferenciaGuiada({ itens, testID = "conf-guiada" }: { itens: ItemConf[]; testID?: string }) {
  const [i, setI] = useState(0);
  const [editando, setEditando] = useState(false);
  const [corrigidos, setCorrigidos] = useState(0);
  const [pulou, setPulou] = useState(false);
  const [antes, setAntes] = useState("");
  if (!itens.length) return null;
  if (i >= itens.length && pulou) {
    return (
      <View style={[s.card, s.fim, { borderColor: colors.warning }]} testID={`${testID}-depois`}>
        <MaterialCommunityIcons name="clipboard-alert-outline" size={32} color={colors.warning} />
        <View style={{ flex: 1 }}>
          <Text style={s.t}>Confira no formulário</Text>
          <Text style={s.small}>Os dados lidos já estão preenchidos abaixo. Confira cada um antes de ver o resultado.</Text>
        </View>
        <Pressable onPress={() => { setI(0); setCorrigidos(0); setPulou(false); }} hitSlop={8} style={s.linkBt} accessibilityRole="button" testID={`${testID}-rever`}><Text style={s.link}>Conferir agora</Text></Pressable>
      </View>
    );
  }
  if (i >= itens.length) {
    return (
      <View style={[s.card, s.fim]} testID={`${testID}-fim`}>
        <MaterialCommunityIcons name="check-decagram" size={32} color={colors.success} />
        <View style={{ flex: 1 }}>
          <Text style={s.t}>Tudo conferido</Text>
          <Text style={s.small}>{corrigidos ? `Você corrigiu ${corrigidos} ${corrigidos === 1 ? "dado" : "dados"}. ` : ""}Agora é só seguir para o resultado.</Text>
        </View>
        <Pressable onPress={() => { setI(0); setCorrigidos(0); }} hitSlop={8} style={s.linkBt} accessibilityRole="button" testID={`${testID}-rever`}><Text style={s.link}>Rever</Text></Pressable>
      </View>
    );
  }
  const it = itens[i];
  const valores = () => it.campos.map((c) => c.bruto ?? c.valor).join("|");
  const prox = (corrigiu: boolean) => { if (corrigiu && valores() !== antes) setCorrigidos((n) => n + 1); setEditando(false); setI(i + 1); };
  const so = it.campos.length === 1 && it.campos[0].rotulo === it.titulo;  // não repete o nome do campo
  return (
    <View style={s.card} testID={testID}>
      <View style={s.topo}>
        <MaterialCommunityIcons name="file-check-outline" size={24} color={colors.brandPrimary} />
        <Text style={[s.t, { flex: 1 }]}>Confira o que veio do documento</Text>
        <Text style={s.passo} testID={`${testID}-passo`}>{i + 1} de {itens.length}</Text>
      </View>
      <View style={s.barra}><View style={[s.barraIn, { width: `${((i + 1) / itens.length) * 100}%` }]} /></View>
      <Text style={s.item}>{it.titulo}</Text>
      {it.campos.map((c) => (
        <View key={c.rotulo} style={s.linha}>
          {so ? null : <Text style={s.rot}>{c.rotulo}</Text>}
          {editando && c.opcoes ? (
            <View style={s.chips}>
              {c.opcoes.map((o) => {
                const on = (c.bruto ?? c.valor) === o.v;
                return (
                  <Pressable key={o.v} testID={`${testID}-op-${o.v}`} onPress={() => c.set(o.v)} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} style={[s.chip, on && s.chipOn]}>
                    <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{o.r}</Text>
                  </Pressable>
                );
              })}
            </View>
          ) : editando ? (
            <TextInput testID={`${testID}-edit-${c.rotulo}`} value={c.valor} onChangeText={c.set} style={s.inp} placeholderTextColor={colors.muted} />
          ) : <Text style={s.val} testID={`${testID}-valor`}>{c.valor || "—"}</Text>}
        </View>
      ))}
      <Text style={s.small}>{editando ? "Corrija o que estiver diferente do seu documento e toque em Salvar." : "Está igual ao seu documento?"}</Text>
      <View style={s.bts}>
        {editando ? (
          <Pressable testID={`${testID}-salvar`} onPress={() => prox(true)} style={[s.bt, s.btOk]} accessibilityRole="button"><MaterialCommunityIcons name="content-save-outline" size={20} color={colors.onBrandPrimary} /><Text style={s.btOkT}>Salvar</Text></Pressable>
        ) : (
          <>
            <Pressable testID={`${testID}-certo`} onPress={() => prox(false)} style={[s.bt, s.btOk]} accessibilityRole="button"><MaterialCommunityIcons name="check" size={20} color={colors.onBrandPrimary} /><Text style={s.btOkT}>Está certo</Text></Pressable>
            <Pressable testID={`${testID}-corrigir`} onPress={() => { setAntes(valores()); setEditando(true); }} style={[s.bt, s.btSec]} accessibilityRole="button"><MaterialCommunityIcons name="pencil-outline" size={20} color={colors.brandPrimary} /><Text style={s.btSecT}>Corrigir</Text></Pressable>
          </>
        )}
      </View>
      <Pressable onPress={() => { setPulou(true); setI(itens.length); }} hitSlop={8} style={s.linkBt} accessibilityRole="button" testID={`${testID}-pular`}><Text style={[s.link, { textAlign: "center" }]}>Conferir depois, direto no formulário</Text></Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  fim: { flexDirection: "row", alignItems: "center", borderColor: colors.success },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  passo: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandTertiary, backgroundColor: colors.brandTertiary, paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radius.pill, overflow: "hidden" },
  barra: { height: 6, borderRadius: 3, backgroundColor: colors.brandTertiary, overflow: "hidden" },
  barraIn: { height: 6, backgroundColor: colors.brandPrimary },
  item: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  linha: { gap: 2, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  rot: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  val: { fontSize: fontSize.lg, color: colors.onSurface, fontWeight: "800" },
  inp: { minHeight: 48, borderWidth: 2, borderColor: colors.brandPrimary, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  bts: { flexDirection: "row", gap: spacing.sm },
  bt: { flex: 1, minHeight: 52, flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", borderRadius: radius.md },
  btOk: { backgroundColor: colors.brandPrimary },
  btOkT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  btSec: { borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  btSecT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.base },
  link: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  linkBt: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.xs },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, justifyContent: "center", backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
