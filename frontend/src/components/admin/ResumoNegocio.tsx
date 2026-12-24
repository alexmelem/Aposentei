import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Resumo do negócio na abertura do painel da equipe. */
export function ResumoNegocio({ bottom, abrir }: { bottom: number; abrir: (tab: string) => void }) {
  const [d, setD] = useState<any>(null);
  const [erro, setErro] = useState(false);
  const [ref, setRef] = useState(false);
  const router = useRouter();
  const wide = useWindowDimensions().width >= 768;
  const load = useCallback(async () => { try { setD(await api<any>("/admin/resumo")); setErro(false); } catch { setErro(true); } finally { setRef(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  if (!d) return <View style={{ padding: spacing.xl }}>{erro ? <Text style={s.p}>Não foi possível carregar o resumo.</Text> : <ActivityIndicator color={colors.brandPrimary} />}</View>;
  const varia = d.receita_mes_anterior ? Math.round(((d.receita_mes - d.receita_mes_anterior) / d.receita_mes_anterior) * 100) : null;
  const kpis: { k: string; rot: string; v: string; nota?: string; icone: string; alerta?: boolean; ir?: () => void }[] = [
    { k: "receita", rot: "Receita do mês", v: brl(d.receita_mes), nota: varia === null ? `${d.pedidos_pagos_mes} pagamento(s)` : `${varia >= 0 ? "+" : ""}${varia}% sobre o mês passado`, icone: "cash-multiple", ir: () => abrir("financeiro") },
    { k: "assinantes", rot: "Assinantes ativos", v: String(d.assinantes), nota: Object.entries(d.por_plano || {}).map(([p, n]) => `${p}: ${n}`).join(" · ") || "—", icone: "account-check", ir: () => abrir("escritorios") },
    { k: "recorrente", rot: "Receita recorrente por mês", v: brl(d.receita_recorrente), nota: "assinaturas ativas pela tabela atual (Básico 69,90 · Intermediário 149,90 · Pró 229,90), sem descontos de 2º/3º perfil", icone: "chart-line", ir: () => abrir("financeiro") },
    { k: "inadimplentes", rot: "Espaços com assinatura atrasada", v: String(d.inadimplentes), nota: d.inadimplentes ? "ver financeiro" : "nenhuma assinatura em atraso", icone: "alert-octagon", alerta: d.inadimplentes > 0, ir: () => abrir("financeiro") },
    { k: "creditos", rot: "Créditos avulsos vendidos", v: String(d.creditos_vendidos_mes), nota: `${brl(d.creditos_receita_mes)} · ${d.creditos_usados_mes} usados no mês`, icone: "wallet", ir: () => abrir("creditos") },
    { k: "taxa", rot: "Taxa da Conta Digital", v: brl(d.taxa_conta_digital_mes), nota: `${d.contas_digitais} conta(s) aberta(s)`, icone: "bank-outline", ir: () => router.push("/admin/conta-digital" as any) },
    { k: "escritorios", rot: "Espaços", v: String(d.escritorios), nota: `${d.escritorios_novos_mes} novo(s) no mês`, icone: "office-building", ir: () => abrir("escritorios") },
  ];
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={ref} onRefresh={() => { setRef(true); load(); }} />} testID="admin-resumo"><Blocos>
      <Text style={s.h}>Como está o negócio neste mês</Text>
      <View style={s.grid}>
        {kpis.map((x) => (
          <Pressable key={x.k} testID={`admin-kpi-${x.k}`} onPress={x.ir} style={[s.kpi, { flexBasis: wide ? "31%" : "47%" }, x.alerta && { borderColor: colors.error }]} accessibilityRole="button">
            <MaterialCommunityIcons name={x.icone as any} size={22} color={x.alerta ? colors.error : colors.brandPrimary} />
            <Text style={s.rot}>{x.rot}</Text>
            <Text style={[s.v, x.alerta && { color: colors.error }]}>{x.v}</Text>
            {x.nota ? <Text style={s.p} numberOfLines={2}>{x.nota}</Text> : null}
          </Pressable>
        ))}
      </View>
    </Blocos></ScrollView>
  );
}

const s = StyleSheet.create({
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, minHeight: 120, gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  rot: { fontSize: 13, fontWeight: "700", color: colors.muted },
  v: { fontSize: 24, fontWeight: "900", color: colors.onSurface },
  p: { fontSize: 12, color: colors.muted },
});
