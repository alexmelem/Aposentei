import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";

/** Tempo de contribuição e Média e rendimentos: escolhe o cliente, depois o caso; a calculadora vem primeiro, a importação dos documentos fica embaixo. */
export function AbaTempoVinculos({ tipo, casos, clientes, casoInicial, onAbrirCasos, onIrMedia, onIrTempo }: {
  tipo: "tempo" | "vinculos"; casos: any[]; clientes: any[]; casoInicial?: string | null; onAbrirCasos: () => void; onIrMedia?: (caso: string) => void; onIrTempo?: (caso: string) => void;
}) {
  const ativos = casos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const ini = ativos.find((c) => c.case_id === casoInicial);
  const [cliSel, setCli] = useState<string>(ini?.client_id || "");
  const [sel, setSel] = useState<string>(ini?.case_id || "");
  const cli = cliSel || clientes[0]?.client_id || "";  // sempre um cliente escolhido (não existe "todos")
  const doCli = ativos.filter((c) => c.client_id === cli);
  const atual = doCli.find((c) => c.case_id === sel)?.case_id || doCli[0]?.case_id || "";
  const tid = `aba-${tipo}`;
  const chip = (on: boolean) => [s.chip, on && s.chipOn];
  return (
    <View style={{ gap: spacing.md }} testID={tid}>
      <View style={s.card}>
        <Text style={s.h}>{tipo === "tempo" ? "Tempo de contribuição" : "Média e rendimentos"}</Text>
        <Text style={s.p}>{tipo === "tempo" ? "Escolha o cliente e o caso: vínculos, idade, regras e a regra indicada ficam aqui." : "Escolha o cliente e o caso: salários mês a mês, média e o valor do benefício (RMI)."}</Text>
        <Text style={s.lab}>Cliente</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          {clientes.map((c) => (
            <Pressable key={c.client_id} onPress={() => { setCli(c.client_id); setSel(""); }} style={chip(cli === c.client_id)} testID={`${tid}-cli-${c.client_id}`} accessibilityRole="button" accessibilityState={{ selected: cli === c.client_id }} aria-selected={cli === c.client_id}>
              <Text style={[s.chipT, cli === c.client_id && s.chipTOn]} numberOfLines={1}>{c.name}</Text>
            </Pressable>
          ))}
        </ScrollView>
        <Text style={s.lab}>Caso</Text>
        {doCli.length ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
            {doCli.map((c) => (
              <Pressable key={c.case_id} onPress={() => setSel(c.case_id)} style={chip(atual === c.case_id)} testID={`${tid}-item-${c.case_id}`} accessibilityRole="button" accessibilityState={{ selected: atual === c.case_id }} aria-selected={atual === c.case_id}>
                <Text style={[s.chipT, atual === c.case_id && s.chipTOn]} numberOfLines={1}>{c.title}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : (
          <>
            <Text style={s.p} testID={`${tid}-vazio`}>{clientes.length ? "Este cliente ainda não tem caso." : "Cadastre um cliente e abra um caso para começar."}</Text>
            <Pressable onPress={onAbrirCasos} style={s.bt} testID={`${tid}-abrir`} accessibilityRole="button"><Text style={s.btT}>Abrir um caso</Text></Pressable>
          </>
        )}
      </View>
      {atual ? (tipo === "tempo" ? <PeriodosContribuicao key={atual} casoId={atual} comResumo onAbrirMedia={() => onIrMedia?.(atual)} /> : <SalariosContribuicao key={atual} casoId={atual} onAbrirTempo={onIrTempo ? () => onIrTempo(atual) : undefined} />) : null}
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
