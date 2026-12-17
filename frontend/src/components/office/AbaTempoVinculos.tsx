import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";
import { FichaCliente } from "@/src/components/office/FichaCliente";

type Item = { id: string; nome: string };

/** Atalhos da barra inferior do advogado: Tempo de contribuição (por caso) e Controle de vínculos (por cliente), na própria aba. */
export function AbaTempoVinculos({ tipo, casos, clientes, onAbrirCasos }: {
  tipo: "tempo" | "vinculos"; casos: any[]; clientes: any[]; onAbrirCasos: () => void;
}) {
  const itens: Item[] = tipo === "tempo"
    ? casos.filter((c) => !["encerrado", "arquivado"].includes(c.status)).map((c) => ({ id: c.case_id, nome: c.title }))
    : clientes.map((c) => ({ id: c.client_id, nome: c.name }));
  const [sel, setSel] = useState<string>(itens[0]?.id || "");
  const atual = itens.find((i) => i.id === sel) ? sel : itens[0]?.id || "";
  const tid = `aba-${tipo}`;
  const router = useRouter();
  return (
    <View style={{ gap: spacing.md }} testID={tid}>
      <View style={s.card}>
        <Text style={s.h}>{tipo === "tempo" ? "Tempo de contribuição" : "Controle de vínculos"}</Text>
        <Text style={s.p}>{tipo === "tempo" ? "Escolha o caso: períodos, regras e relatório ficam nesta aba." : "Escolha o cliente: documentos, CNIS e a linha do tempo dos vínculos ficam nesta aba."}</Text>
        {itens.length ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }}>
            {itens.map((i) => (
              <Pressable key={i.id} onPress={() => setSel(i.id)} style={[s.chip, atual === i.id && s.chipOn]} testID={`${tid}-item-${i.id}`}
                accessibilityRole="button" accessibilityState={{ selected: atual === i.id }}>
                <Text style={[s.chipT, atual === i.id && s.chipTOn]} numberOfLines={1}>{i.nome}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : (
          <>
            <Text style={s.p} testID={`${tid}-vazio`}>{tipo === "tempo" ? "Nenhum caso aberto ainda." : "Nenhum cliente cadastrado ainda."}</Text>
            <Pressable onPress={onAbrirCasos} style={s.bt} testID={`${tid}-abrir`} accessibilityRole="button">
              <Text style={s.btT}>{tipo === "tempo" ? "Abrir um caso" : "Cadastrar cliente"}</Text>
            </Pressable>
          </>
        )}
      </View>
      {atual && tipo === "tempo" ? (
        <View style={{ flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" }}>
          {[["/planejamento", "Planejamento previdenciário"], ["/bpc", "BPC/LOAS"], ["/salarios", "Salários"], ["/painel-caso", "Painel do caso"]].map(([r, t]) => (
            <Pressable key={r} onPress={() => router.push({ pathname: r, params: { caso: atual } } as never)} style={s.at} testID={`${tid}-ir${r.replace("/", "-")}`} accessibilityRole="button">
              <Text style={s.atT}>{t} →</Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      {atual ? (tipo === "tempo" ? <PeriodosContribuicao key={atual} casoId={atual} /> : <FichaCliente key={atual} cid={atual} />) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  chip: { minHeight: 44, maxWidth: 260, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  chipTOn: { color: colors.onBrandPrimary },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  at: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  atT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
