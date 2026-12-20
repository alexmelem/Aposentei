import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { SUFIXO_PERFIL } from "@/src/utils/nomePerfil";

const brl = (v: number) => `R$ ${v.toFixed(2).replace(".", ",")}`;
const ICONE: Record<string, string> = { escritorio: "scale-balance", contabil: "calculator-variant-outline", empresa: "office-building-outline" };

/** O que cada perfil inclui (módulos e serviços), para escolher antes de assinar. Cada perfil tem a sua assinatura. */
export function VitrinePerfis({ atual }: { atual?: string | null }) {
  const [d, setD] = useState<any>(null);
  const [erro, setErro] = useState(false);
  const [sel, setSel] = useState<string>(atual || "escritorio");
  const [todos, setTodos] = useState(false);
  useEffect(() => { api<any>("/planos/perfis").then(setD).catch(() => setErro(true)); }, []);
  useEffect(() => { if (atual) setSel(atual); }, [atual]);
  if (erro) return null;
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  const p = d.perfis.find((x: any) => x.perfil === sel) || d.perfis[0];
  const lista = todos ? p.servicos : p.servicos.slice(0, 5);
  const [d2, d3] = d.desconto_multiperfil || [10, 20];
  return (
    <View style={s.card} testID="vitrine-perfis">
      <Text style={s.h}>O que cada perfil inclui</Text>
      <Text style={s.p}>Cada perfil tem a sua assinatura. Precisa de mais de um? O 2º sai com {d2}% e o 3º com {d3}% de desconto.</Text>
      <View style={s.tabs} accessibilityRole="tablist">
        {d.perfis.map((x: any) => (
          <Pressable key={x.perfil} testID={`vitrine-perfil-${x.perfil}`} onPress={() => { setSel(x.perfil); setTodos(false); }} accessibilityRole="tab" accessibilityState={{ selected: sel === x.perfil }} aria-selected={sel === x.perfil}
            style={[s.tab, sel === x.perfil && s.tabOn]}>
            <MaterialCommunityIcons name={ICONE[x.perfil] as any} size={20} color={sel === x.perfil ? colors.onBrandPrimary : colors.brandPrimary} />
            <Text style={[s.tabT, sel === x.perfil && { color: colors.onBrandPrimary }]}>{SUFIXO_PERFIL[x.perfil]}</Text>
          </Pressable>
        ))}
      </View>
      <View style={{ gap: 2 }}>
        <Text style={s.nome} testID="vitrine-nome">{p.nome}{atual === p.perfil ? " · seu perfil" : ""}</Text>
        <Text style={s.p}>{p.para}{p.a_partir_de ? <> · a partir de <Text style={{ fontWeight: "800" }}>{brl(p.a_partir_de).replace(" ", "\u00a0")}</Text>/mês no plano anual</> : null}</Text>
      </View>
      {p.modulos.length ? (
        <View style={{ gap: spacing.xs }}>
          <Text style={s.sub}>Gestão do dia a dia</Text>
          <View style={s.chips}>{p.modulos.map((m: string) => <View key={m} style={s.chip}><Text style={s.chipT}>{m}</Text></View>)}</View>
        </View>
      ) : null}
      <View style={{ gap: spacing.xs }} testID="vitrine-servicos">
        <Text style={s.sub}>Serviços ({p.servicos.length})</Text>
        {lista.map((x: any) => (
          <View key={x.nome} style={s.item}>
            <MaterialCommunityIcons name="check-circle" size={18} color={colors.success} />
            <View style={{ flex: 1 }}>
              <Text style={[s.p, { color: colors.onSurface }]}>{x.nome}</Text>
              {x.compartilhado.length ? <Text style={s.tag}>também no {x.compartilhado.map((o: string) => SUFIXO_PERFIL[o]).join(" e ")}</Text> : null}
            </View>
          </View>
        ))}
        {p.servicos.length > 5 ? (
          <Pressable testID="vitrine-ver-todos" onPress={() => setTodos(!todos)} style={s.mais} accessibilityRole="button">
            <Text style={s.maisT}>{todos ? "Ver menos" : `Ver todos os ${p.servicos.length} serviços`}</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  nome: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  tabs: { flexDirection: "row", gap: spacing.xs },
  tab: { flex: 1, minHeight: 48, flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary },
  tabOn: { backgroundColor: colors.brandPrimary },
  tabT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { paddingHorizontal: spacing.sm, paddingVertical: 6, borderRadius: radius.pill, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.divider },
  chipT: { fontSize: fontSize.sm, color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 32 },
  tag: { fontSize: 12, color: colors.muted },
  mais: { minHeight: 44, justifyContent: "center" },
  maisT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
});
