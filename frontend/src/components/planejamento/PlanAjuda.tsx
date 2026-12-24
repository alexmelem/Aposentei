import { ReactNode, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** O que cada forma de contribuir significa, em linguagem simples (mostrado ao tocar na lâmpada). */
export const AJUDA_CATEGORIA: Record<string, string> = {
  parar: "Não paga mais nada ao INSS. Serve para ver até onde o tempo de hoje já leva (só regras por idade costumam sobrar).",
  individual: "Quem trabalha por conta própria ou não trabalha e quer contribuir. Paga 20% sobre o valor escolhido (do mínimo ao teto) e vale para todas as regras.",
  empregado: "Trabalha com carteira assinada: o desconto vem no salário pela tabela progressiva e a empresa recolhe.",
  simplificado: "Paga 11% do salário mínimo. Mais barato, mas conta só para aposentadoria por idade e o valor fica no mínimo.",
  mei: "Microempreendedor: o DAS já inclui 5% do mínimo. Conta só para aposentadoria por idade, no valor do mínimo.",
  baixa_renda: "Para quem não tem renda própria, cuida da casa e está no CadÚnico com renda familiar até 2 mínimos. Paga 5% do mínimo; só idade.",
};
export const AJUDA_PERIODO: Record<string, string> = {
  mensal: "Paga todo mês, até o dia 15 do mês seguinte. É o jeito mais comum e evita perder a qualidade de segurado.",
  trimestral: "Junta 3 meses e paga de uma vez (só contribuinte individual e facultativo pelo mínimo). Menos guias para lembrar.",
  semestral: "Guarda o valor e paga a cada 6 meses. Atenção: pagar em atraso tem multa e juros, e a carência só conta a partir do 1º pagamento em dia.",
};

/** Lâmpada: toque para ver a explicação logo abaixo. */
export function Lampada({ texto, testID, children }: { texto: string; testID: string; children?: ReactNode }) {
  const [aberta, setAberta] = useState(false);
  return (
    <View style={{ gap: spacing.xs }}>
      <View style={a.linha}>
        <View style={{ flex: 1 }}>{children}</View>
        <Pressable onPress={() => setAberta(!aberta)} hitSlop={8} style={a.lamp} accessibilityRole="button" accessibilityLabel="Ver explicação"
          accessibilityState={{ expanded: aberta }} testID={testID}>
          <MaterialCommunityIcons name={aberta ? "lightbulb-on" : "lightbulb-on-outline"} size={24} color={colors.warning} />
        </Pressable>
      </View>
      {aberta ? <Text style={a.dica} testID={`${testID}-texto`}>💡 {texto}</Text> : null}
    </View>
  );
}

/** Escolha com lâmpada: na lâmpada aberta, cada opção vem explicada e tocar na explicação já escolhe. */
export function EscolhaLampada({ opcoes, valor, onEscolher, ajuda, testID }:
  { opcoes: { id: string; nome: string }[]; valor: string; onEscolher: (id: string) => void; ajuda: Record<string, string>; testID: string }) {
  const [aberta, setAberta] = useState(false);
  return (
    <View style={{ gap: spacing.xs }}>
      <View style={a.linha}>
        <View style={[a.chips, { flex: 1 }]}>
          {opcoes.map((k) => {
            const on = valor === k.id;
            return (
              <Pressable key={k.id} onPress={() => onEscolher(k.id)} style={[a.chip, on && a.chipOn]} testID={`${testID}-${k.id}`} accessibilityRole="button" accessibilityState={{ selected: on }}>
                <Text style={[a.chipT, on && a.chipTOn]}>{on ? "✓ " : ""}{k.nome}</Text>
              </Pressable>
            );
          })}
        </View>
        <Pressable onPress={() => setAberta(!aberta)} hitSlop={8} style={a.lamp} accessibilityRole="button" accessibilityLabel="Não sei qual escolher"
          accessibilityState={{ expanded: aberta }} testID={`${testID}-lampada`}>
          <MaterialCommunityIcons name={aberta ? "lightbulb-on" : "lightbulb-on-outline"} size={24} color={colors.warning} />
        </Pressable>
      </View>
      {aberta ? (
        <View style={a.caixa} testID={`${testID}-lampada-lista`}>
          <Text style={a.caixaT}>💡 Toque na explicação para escolher:</Text>
          {opcoes.map((k) => (
            <Pressable key={k.id} onPress={() => { onEscolher(k.id); setAberta(false); }} style={[a.op, valor === k.id && a.opOn]} accessibilityRole="button" testID={`${testID}-explica-${k.id}`}>
              <Text style={a.opN}>{k.nome}</Text>
              {ajuda[k.id] ? <Text style={a.opD}>{ajuda[k.id]}</Text> : null}
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
}

/** Cabeçalho de passo: número em círculo, título e situação (feito ou não). */
export function Passo({ n, titulo, sub, feito, children, testID }: { n: number; titulo: string; sub?: string; feito?: boolean; children: ReactNode; testID: string }) {
  return (
    <View style={a.passo} testID={testID}>
      <View style={a.passoTopo}>
        <View style={[a.num, feito && { backgroundColor: colors.success }]}>
          {feito ? <MaterialCommunityIcons name="check" size={18} color={colors.onSuccess} /> : <Text style={a.numT}>{n}</Text>}
        </View>
        <View style={{ flex: 1 }}>
          <Text style={a.passoT} accessibilityRole="header">{titulo}</Text>
          {sub ? <Text style={a.passoS}>{sub}</Text> : null}
        </View>
      </View>
      {children}
    </View>
  );
}

/** Seção recolhível (opcionais), para a tela não ficar carregada. */
export function Recolhivel({ titulo, icone, resumo, inicial, children, testID }: { titulo: string; icone: string; resumo?: string; inicial?: boolean; children: ReactNode; testID: string }) {
  const [ab, setAb] = useState(!!inicial);
  return (
    <View style={a.rec} testID={testID}>
      <Pressable onPress={() => setAb(!ab)} style={a.recTopo} accessibilityRole="button" accessibilityState={{ expanded: ab }} testID={`${testID}-abrir`}>
        <MaterialCommunityIcons name={icone as never} size={22} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={a.recT}>{titulo}</Text>
          {resumo && !ab ? <Text style={a.passoS} numberOfLines={1}>{resumo}</Text> : null}
        </View>
        <MaterialCommunityIcons name={ab ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {ab ? <View style={{ gap: spacing.xs }}>{children}</View> : null}
    </View>
  );
}

/** Quadradinho de número (painel de resumo). */
export function Numero({ rotulo, valor, icone, testID }: { rotulo: string; valor: string; icone: string; testID: string }) {
  return (
    <View style={a.tile} testID={testID}>
      <MaterialCommunityIcons name={icone as never} size={20} color={colors.brandSecondary} />
      <Text style={[a.tileV, valor.length > 9 && { fontSize: fontSize.sm }]} numberOfLines={3}>{valor}</Text>
      <Text style={a.tileR} numberOfLines={2}>{rotulo}</Text>
    </View>
  );
}

const a = StyleSheet.create({
  linha: { flexDirection: "row", alignItems: "flex-start", gap: spacing.xs },
  lamp: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: radius.pill, backgroundColor: colors.warningContainer },
  dica: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, maxWidth: "100%" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  caixa: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.warningContainer },
  caixaT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.warning },
  op: { gap: 2, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, minHeight: 44 },
  opOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  opN: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  opD: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  passo: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  passoTopo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  num: { width: 34, height: 34, borderRadius: 17, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandPrimary },
  numT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  passoT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  passoS: { fontSize: fontSize.sm, color: colors.muted },
  rec: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  recTopo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  recT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  tile: { flex: 1, minWidth: 96, gap: 2, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  tileV: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandTertiary },
  tileR: { fontSize: 12, color: colors.onBrandTertiary },
});
