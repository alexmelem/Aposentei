import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: v > 0 && v < 1 ? 4 : 2 })}`;
const nCham = (n: number) => `${n} ${n === 1 ? "chamada" : "chamadas"}`;
const mesDe = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
const TIPO: Record<string, string> = { escritorio: "Escritório", contabil: "Contábil", empresa: "Empresa", consumidor: "Consumidor", equipe: "Equipe", visitante: "Visitante" };

/** Equipe: quanto cada serviço e cada cliente gasta de IA no mês, para ajustar limites e preços. */
export default function CustosIa() {
  const insets = useSafeAreaInsets();
  const [mes, setMes] = useState(mesDe(new Date()));
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState(false);
  useFocusEffect(useCallback(() => {
    setD(null); setErr(false);
    api<any>(`/admin/custos-ia?mes=${mes}`).then(setD).catch(() => setErr(true));
  }, [mes]));
  const mover = (n: number) => { const [y, m] = mes.split("-").map(Number); setMes(mesDe(new Date(y, m - 1 + n, 1))); };
  return (
    <View style={s.root}>
      <ScreenHeader title="Custo de IA" />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]}><Blocos>
        <View style={s.row}>
          <Pressable testID="custos-mes-ant" onPress={() => mover(-1)} style={s.nav} accessibilityRole="button" accessibilityLabel="Mês anterior"><Text style={s.navT}>‹</Text></Pressable>
          <Text style={s.h} testID="custos-mes">{mes.split("-").reverse().join("/")}</Text>
          <Pressable testID="custos-mes-prox" onPress={() => mover(1)} style={s.nav} accessibilityRole="button" accessibilityLabel="Próximo mês"><Text style={s.navT}>›</Text></Pressable>
        </View>
        {err ? <Text style={s.err}>Não foi possível carregar.</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="custos-total">
            <Text style={s.lbl}>Total do mês</Text>
            <Text style={s.big}>{brl(d.total)}</Text>
            <Text style={s.small}>{nCham(d.chamadas)} de IA · estimativa pelos tokens informados pelo provedor, dólar a R$ {d.usd_brl.toFixed(2).replace(".", ",")}</Text>
          </View>
          <Text style={s.h2}>Por serviço</Text>
          {d.servicos.length ? d.servicos.map((x: any) => (
            <View key={x.servico} style={s.card} testID={`custos-serv-${x.servico}`}>
              <Text style={s.t}>{x.nome}</Text>
              <View style={s.row2}><Text style={s.small}>{nCham(x.chamadas)}{x.usos ? ` · ${x.usos} usos` : ""}</Text><Text style={s.v}>{brl(x.custo)}</Text></View>
              {x.custo_por_uso != null ? <Text style={s.small}>Custo médio por uso: {brl(x.custo_por_uso)}</Text> : null}
            </View>
          )) : <Text style={s.small}>Sem uso de IA registrado neste mês.</Text>}
          <Text style={s.h2}>Por cliente</Text>
          {d.clientes.map((c: any, i: number) => (
            <View key={i} style={[s.card, c.margem != null && c.margem < 0 && { borderColor: colors.error }]} testID={`custos-cli-${i}`}>
              <Text style={s.t}>{c.nome}</Text>
              <View style={s.row2}><Text style={s.small}>{TIPO[c.tipo] || c.tipo} · {nCham(c.chamadas)}</Text><Text style={s.v}>{brl(c.custo)}</Text></View>
              {c.mensalidade ? <Text style={[s.small, c.margem < 0 && { color: colors.error, fontWeight: "700" }]}>Mensalidade {brl(c.mensalidade)} · {c.margem < 0 ? `prejuízo de ${brl(-c.margem)}` : `sobra ${brl(c.margem)}`}</Text> : null}
            </View>
          ))}
        </>)}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
  row: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.md },
  row2: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.sm },
  nav: { width: 48, height: 48, borderRadius: 24, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  navT: { fontSize: 28, color: colors.onSurface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  big: { fontSize: 28, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  v: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted, flexShrink: 1 },
  err: { fontSize: fontSize.base, color: colors.error },
});
