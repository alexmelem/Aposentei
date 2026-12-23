import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";
import { PlanejamentoPrevidenciario } from "@/src/components/PlanejamentoPrevidenciario";

/** Tempo de contribuição e Média e rendimentos do cliente e do caso escolhidos na faixa superior (a escolha fica só lá). */
export function AbaTempoVinculos({ tipo, casos, clientes, cliente, caso, onAbrirCasos, onIrMedia, onIrTempo, onEscolherCliente, docsAbertos }: {
  tipo: "tempo" | "vinculos" | "planejamento"; casos: any[]; clientes: any[]; cliente?: string | null; caso?: string | null; onAbrirCasos: () => void; onIrMedia?: (caso: string) => void; onIrTempo?: (caso: string) => void; onEscolherCliente: () => void; docsAbertos?: boolean;
}) {
  const ativos = casos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const atual = (cliente && ativos.find((c) => c.case_id === caso && c.client_id === cliente)?.case_id) || "";
  const tid = `aba-${tipo}`;
  return (
    <View style={{ gap: spacing.md }} testID={tid}>
      {!atual ? (
        <View style={s.card}>
          <Text style={s.h}>{tipo === "tempo" ? "Tempo de contribuição" : tipo === "planejamento" ? "Planejamento previdenciário" : "Média e rendimentos"}</Text>
          <Text style={s.p} testID={`${tid}-vazio`}>{!clientes.length ? "Cadastre um cliente e abra um caso para começar." : !cliente ? "Escolha o cliente na faixa acima." : "Este cliente ainda não tem caso aberto."}</Text>
          {clientes.length && !cliente ? <Pressable onPress={onEscolherCliente} style={s.bt} testID={`${tid}-escolher`} accessibilityRole="button"><Text style={s.btT}>Escolher o cliente</Text></Pressable>
            : <Pressable onPress={onAbrirCasos} style={s.bt} testID={`${tid}-abrir`} accessibilityRole="button"><Text style={s.btT}>{clientes.length ? "Abrir um caso" : "Cadastrar cliente"}</Text></Pressable>}
        </View>
      ) : tipo === "planejamento" ? (
        <View style={{ gap: spacing.sm }}>
          <Text style={s.p} testID="aba-planejamento-fonte">Usa o Tempo de contribuição e a Média deste caso. Informe só como o cliente vai contribuir, como prefere pagar e o valor que quer alcançar.</Text>
          <PlanejamentoPrevidenciario key={atual} casoId={atual} aoIrTempo={onIrTempo ? () => onIrTempo(atual) : undefined} />
        </View>
      ) : tipo === "tempo" ? <PeriodosContribuicao key={atual} casoId={atual} comResumo docsAbertos={docsAbertos} onAbrirMedia={() => onIrMedia?.(atual)} />
        : <SalariosContribuicao key={atual} casoId={atual} onAbrirTempo={onIrTempo ? () => onIrTempo(atual) : undefined} />}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  chip: { minHeight: 44, maxWidth: 280, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
