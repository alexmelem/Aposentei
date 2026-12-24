import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const ETAPAS: [string, string][] = [["vendido", "Vendido"], ["nota", "Nota"], ["cobrado", "Cobrado"], ["recebido", "Recebido"]];

/** Painel de vendas e notas: notas de serviço e produto por mês, mais vendidos e o andamento de cada venda. */
export default function PainelVendas() {
  const [ano, setAno] = useState(new Date().getFullYear());
  const [d, setD] = useState<any>(null);
  const [aba, setAba] = useState<"servicos" | "produtos">("servicos");
  const load = useCallback(() => { setD(null); api<any>(`/office/painel-vendas?ano=${ano}`).then(setD).catch((e) => setD({ erro: msgErro(e, "Sem acesso ao painel. Peça ao dono do escritório para liberar o Fiscal.") })); }, [ano]);
  useEffect(() => { load(); }, [load]);
  const maior = d?.meses ? Math.max(1, ...d.meses.map((m: any) => m.servico_valor + m.produto_valor)) : 1;
  const top = d ? (aba === "servicos" ? d.servicos_top : d.produtos_top) : [];
  return (
    <View style={s.root}>
      <ScreenHeader title="Vendas e notas fiscais" />
      <ScrollView contentContainerStyle={s.scroll} testID="painel-vendas">
        <View style={s.nav}>
          <Pressable testID="pv-anterior" onPress={() => setAno(ano - 1)} style={s.navB} accessibilityLabel="Ano anterior"><MaterialCommunityIcons name="chevron-left" size={28} color={colors.onSurface} /></Pressable>
          <Text style={s.h} testID="pv-ano">{ano}</Text>
          <Pressable testID="pv-proximo" onPress={() => setAno(ano + 1)} style={s.navB} accessibilityLabel="Próximo ano"><MaterialCommunityIcons name="chevron-right" size={28} color={colors.onSurface} /></Pressable>
        </View>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err} testID="pv-erro">{d.erro}</Text> : (<>
          <View style={s.resumo}>
            <View style={s.box}><Text style={s.p}>Notas de serviço</Text><Text style={s.v} numberOfLines={1} adjustsFontSizeToFit>{brl(d.totais.servico_valor)}</Text><Text style={s.p}>{d.totais.servico_qtd} NFS-e</Text></View>
            <View style={s.box}><Text style={s.p}>Notas de produto</Text><Text style={s.v} numberOfLines={1} adjustsFontSizeToFit>{brl(d.totais.produto_valor)}</Text><Text style={s.p}>{d.totais.produto_qtd} NF-e/NFC-e</Text></View>
          </View>
          <View style={s.card} testID="pv-meses">
            <Text style={s.h}>Notas emitidas por mês</Text>
            <View style={s.barras}>
              {d.meses.map((m: any, i: number) => { const tot = m.servico_valor + m.produto_valor; return (
                <View key={m.mes} style={s.col} accessibilityLabel={`${MES[i]}: ${brl(tot)}`}>
                  <View style={s.trilho}>
                    <View style={{ height: `${(m.produto_valor / maior) * 100}%`, backgroundColor: colors.warning, borderTopLeftRadius: 3, borderTopRightRadius: 3 }} />
                    <View style={{ height: `${(m.servico_valor / maior) * 100}%`, backgroundColor: colors.brandPrimary }} />
                  </View>
                  <Text style={s.mesT}>{MES[i]}</Text>
                </View>); })}
            </View>
            <View style={s.leg}><View style={[s.ponto, { backgroundColor: colors.brandPrimary }]} /><Text style={s.p}>Serviço</Text><View style={[s.ponto, { backgroundColor: colors.warning }]} /><Text style={s.p}>Produto</Text></View>
          </View>
          <View style={s.card} testID="pv-top">
            <Text style={s.h}>Mais vendidos e mais faturados</Text>
            <View style={s.abas}>{(["servicos", "produtos"] as const).map((k) => (
              <Pressable key={k} testID={`pv-aba-${k}`} onPress={() => setAba(k)} style={[s.abaB, aba === k && s.abaOn]}><Text style={[s.abaT, aba === k && { color: colors.onBrandPrimary }]}>{k === "servicos" ? "Serviços" : "Produtos"}</Text></Pressable>))}</View>
            {!top.length ? <Text style={s.p}>Sem notas {aba === "servicos" ? "de serviço" : "de produto"} no ano.</Text> : top.map((x: any, i: number) => (
              <View key={i} style={s.item}><Text style={s.pos}>{i + 1}</Text><View style={{ flex: 1, minWidth: 0 }}><Text style={s.t} numberOfLines={1}>{x.nome}</Text><Text style={s.p}>{x.qtd} {aba === "servicos" ? "nota(s)" : "unidade(s)"}</Text></View><Text style={s.t}>{brl(x.valor)}</Text></View>
            ))}
          </View>
          <View style={s.card} testID="pv-funil">
            <Text style={s.h}>Andamento das vendas</Text>
            <View style={s.funil}>{ETAPAS.map(([k, t]) => <View key={k} style={s.fBox}><Text style={s.v}>{d.funil[k]}</Text><Text style={s.p}>{t}</Text></View>)}</View>
            {!d.vendas.length ? <Text style={s.p}>Nenhuma venda cobrada ou lançada no ano.</Text> : d.vendas.map((v: any) => (
              <View key={v.id} style={[s.item, { flexDirection: "column", alignItems: "stretch" }]} testID={`pv-venda-${v.id}`}>
                <View style={{ flexDirection: "row", gap: spacing.sm }}>
                  <View style={{ flex: 1, minWidth: 0 }}><Text style={s.t} numberOfLines={1}>{v.cliente || v.descricao}</Text><Text style={s.p} numberOfLines={1}>{v.data.slice(8, 10)}/{v.data.slice(5, 7)} · {v.descricao}{v.nota ? ` · ${v.nota}` : ""}</Text></View>
                  <Text style={s.t}>{brl(v.valor)}</Text>
                </View>
                <View style={s.etapas}>{ETAPAS.map(([k, t]) => { const ok = v.etapas[k]; return (
                  <View key={k} style={[s.et, ok ? { backgroundColor: colors.brandTertiary } : null]}><MaterialCommunityIcons name={ok ? "check-circle" : "circle-outline"} size={14} color={ok ? colors.success : colors.muted} /><Text style={[s.etT, ok && { color: colors.onSurface }]}>{t}</Text></View>); })}
                  {v.vencido ? <Text style={[s.etT, { color: colors.error, fontWeight: "800" }]}>Vencido</Text> : null}
                </View>
              </View>
            ))}
          </View>
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, maxWidth: "100%", width: "100%", alignSelf: "center" },
  nav: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  navB: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  resumo: { flexDirection: "row", gap: spacing.sm },
  box: { flex: 1, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2 },
  v: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  barras: { flexDirection: "row", alignItems: "flex-end", height: 140, gap: 4, marginTop: spacing.xs },
  col: { flex: 1, alignItems: "center", gap: 4 },
  trilho: { width: "100%", height: 116, justifyContent: "flex-end", borderRadius: 3, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  mesT: { fontSize: 11, color: colors.muted },
  leg: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  ponto: { width: 8, height: 8, borderRadius: 4 },
  abas: { flexDirection: "row", gap: spacing.xs },
  abaB: { minHeight: 44, flex: 1, justifyContent: "center", alignItems: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  abaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  abaT: { fontWeight: "700", color: colors.onSurface },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.divider },
  pos: { width: 24, textAlign: "center", fontWeight: "800", color: colors.brandPrimary },
  funil: { flexDirection: "row", gap: spacing.xs },
  fBox: { flex: 1, alignItems: "center", padding: spacing.xs, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  etapas: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 6 },
  et: { flexDirection: "row", alignItems: "center", gap: 3, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 10, backgroundColor: colors.surfaceSecondary },
  etT: { fontSize: 12, color: colors.muted },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontWeight: "700" },
});
