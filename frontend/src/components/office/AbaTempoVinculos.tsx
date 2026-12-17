import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";
import { ResumoTempo } from "@/src/components/office/ResumoTempo";

/** Tempo de contribuição e Média e rendimentos: escolhe o cliente, depois o caso; a calculadora vem primeiro, a importação dos documentos fica embaixo. */
export function AbaTempoVinculos({ tipo, casos, clientes, casoInicial, onAbrirCasos, onIrMedia }: {
  tipo: "tempo" | "vinculos"; casos: any[]; clientes: any[]; casoInicial?: string | null; onAbrirCasos: () => void; onIrMedia?: (caso: string) => void;
}) {
  const ativos = casos.filter((c) => !["encerrado", "arquivado"].includes(c.status));
  const ini = ativos.find((c) => c.case_id === casoInicial);
  const [cli, setCli] = useState<string>(ini?.client_id || "");
  const [sel, setSel] = useState<string>(ini?.case_id || "");
  const doCli = ativos.filter((c) => (cli ? c.client_id === cli : true));
  const atual = doCli.find((c) => c.case_id === sel)?.case_id || doCli[0]?.case_id || "";
  const tid = `aba-${tipo}`;
  const router = useRouter();
  const chip = (on: boolean) => [s.chip, on && s.chipOn];
  return (
    <View style={{ gap: spacing.md }} testID={tid}>
      <View style={s.card}>
        <Text style={s.h}>{tipo === "tempo" ? "Tempo de contribuição" : "Média e rendimentos"}</Text>
        <Text style={s.p}>{tipo === "tempo" ? "Escolha o cliente e o caso: vínculos, idade, regras e a regra indicada ficam aqui." : "Escolha o cliente e o caso: salários mês a mês, média e o valor do benefício (RMI)."}</Text>
        <Text style={s.lab}>Cliente</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
          <Pressable onPress={() => { setCli(""); setSel(""); }} style={chip(!cli)} testID={`${tid}-cli-todos`} accessibilityRole="button"><Text style={[s.chipT, !cli && s.chipTOn]}>Todos</Text></Pressable>
          {clientes.map((c) => (
            <Pressable key={c.client_id} onPress={() => { setCli(c.client_id); setSel(""); }} style={chip(cli === c.client_id)} testID={`${tid}-cli-${c.client_id}`} accessibilityRole="button" accessibilityState={{ selected: cli === c.client_id }}>
              <Text style={[s.chipT, cli === c.client_id && s.chipTOn]} numberOfLines={1}>{c.name}</Text>
            </Pressable>
          ))}
        </ScrollView>
        <Text style={s.lab}>Caso</Text>
        {doCli.length ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
            {doCli.map((c) => (
              <Pressable key={c.case_id} onPress={() => setSel(c.case_id)} style={chip(atual === c.case_id)} testID={`${tid}-item-${c.case_id}`} accessibilityRole="button" accessibilityState={{ selected: atual === c.case_id }}>
                <Text style={[s.chipT, atual === c.case_id && s.chipTOn]} numberOfLines={1}>{c.title}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : (
          <>
            <Text style={s.p} testID={`${tid}-vazio`}>{cli ? "Este cliente ainda não tem caso." : "Nenhum caso aberto ainda."}</Text>
            <Pressable onPress={onAbrirCasos} style={s.bt} testID={`${tid}-abrir`} accessibilityRole="button"><Text style={s.btT}>Abrir um caso</Text></Pressable>
          </>
        )}
      </View>
      {atual && tipo === "tempo" ? <ResumoTempo casoId={atual} onAbrirMedia={() => onIrMedia?.(atual)} /> : null}
      {atual && tipo === "tempo" ? (
        <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
          {[["/planejamento", "Planejamento previdenciário"], ["/bpc", "BPC/LOAS"], ["/painel-caso", "Painel do caso"]].map(([r, t]) => (
            <Pressable key={r} onPress={() => router.push({ pathname: r, params: { caso: atual } } as never)} style={s.at} testID={`${tid}-ir${r.replace("/", "-")}`} accessibilityRole="button">
              <Text style={s.atT}>{t} →</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      {atual ? (tipo === "tempo" ? <PeriodosContribuicao key={atual} casoId={atual} /> : <SalariosContribuicao key={atual} casoId={atual} />) : null}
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
  at: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  atT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
