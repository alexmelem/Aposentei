import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { ETAPAS_GUIA } from "@/src/utils/guia";

const DICA = [
  "Preencha o nome e o contato do cliente e toque em salvar. Em seguida o guia leva você ao serviço.",
  "Toque no serviço que o cliente precisa. O caso é aberto e a trilha começa.",
  "Na trilha, cada etapa pede uma informação. Envie os documentos (a lâmpada explica cada um). Ao terminar, volte ao escritório.",
  "Abra o caso do cliente e gere o relatório, o cálculo ou a peça.",
  "Veja os prazos e compromissos no Calendário. Pronto: você já sabe o caminho!",
];

/** Faixa do acesso guiado: mostra a etapa atual, o que fazer e leva direto até ela. */
export function GuiaEtapas({ etapa, onIr, onProxima, onSair }: { etapa: number; onIr: (n: number) => void; onProxima: () => void; onSair: () => void }) {
  const ultima = etapa >= ETAPAS_GUIA.length;
  return (
    <View style={s.card} testID="guia-etapas" accessibilityRole="summary">
      <View style={s.row}>
        <MaterialCommunityIcons name="map-marker-path" size={22} color={colors.brandPrimary} />
        <Text style={[s.h, { flex: 1 }]}>Estou começando · etapa {Math.min(etapa, ETAPAS_GUIA.length)} de {ETAPAS_GUIA.length}</Text>
        <Pressable onPress={onSair} style={s.sair} testID="guia-sair" accessibilityRole="button"><Text style={s.sairT}>Sair do guia</Text></Pressable>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
        {ETAPAS_GUIA.map((t, i) => { const n = i + 1; const feita = n < etapa; const on = n === etapa; return (
          <View key={t} style={[s.chip, feita && s.chipFeita, on && s.chipOn]} testID={`guia-chip-${n}`}>
            <Text style={[s.chipT, (on || feita) && { color: on ? colors.onBrandPrimary : colors.onSurface }]}>{feita ? "✓ " : `${n}. `}{t}</Text>
          </View>); })}
      </ScrollView>
      <Text style={s.p} testID="guia-dica">{DICA[Math.min(etapa, ETAPAS_GUIA.length) - 1]}</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Pressable onPress={() => onIr(etapa)} style={s.bt} testID="guia-fazer" accessibilityRole="button"><Text style={s.btT}>{ultima ? "Abrir o Calendário" : "Fazer esta etapa"}</Text></Pressable>
        <Pressable onPress={onProxima} style={s.bt2} testID="guia-proxima" accessibilityRole="button"><Text style={s.bt2T}>{ultima ? "Concluir o guia" : "Já fiz · próxima etapa ›"}</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  chip: { minHeight: 36, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: 18, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipFeita: { borderColor: colors.success },
  chipT: { fontSize: 13, fontWeight: "700", color: colors.muted },
  bt: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  bt2: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  bt2T: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  sair: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.xs },
  sairT: { fontSize: 13, fontWeight: "700", color: colors.muted, textDecorationLine: "underline" },
});
