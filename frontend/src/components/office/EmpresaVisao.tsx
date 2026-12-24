import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "./crm/estilo";

const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const dataTxt = (iso: string) => {
  const h = new Date(); const d = new Date(`${iso}T12:00:00`);
  const dif = Math.round((new Date(h.getFullYear(), h.getMonth(), h.getDate()).getTime() - new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) / 86400000);
  return dif === 0 ? "Hoje" : dif === 1 ? "Ontem" : `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
};

export type AbrirGestao = (aba: string, tipo?: "receber" | "pagar") => void;

/** Visão geral do espaço Empresa (modelo do app): saldo em caixa, ações rápidas pela atividade, fluxo por semana, a receber/a pagar e últimas transações. */
export function EmpresaVisao({ onAbrir, wide }: { onAbrir: AbrirGestao; wide?: boolean }) {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const load = useCallback(() => { setCarregando(true); return api<any>("/office/gestao/visao").then((x) => { setD(x); setErr(null); }).catch((e) => setErr(msgErro(e))).finally(() => setCarregando(false)); }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  if (!d) return err ? <Text style={s.err} testID="visao-erro">{err}</Text> : <ActivityIndicator color={colors.brandPrimary} />;

  const serv = d.atividade !== "comercio", est = d.atividade !== "servico";
  const acoes: { k: string; t: string; icon: string; cor: string; on: () => void }[] = [
    est ? { k: "venda", t: "Venda", icon: "tag-plus-outline", cor: colors.success, on: () => onAbrir("venda") }
      : { k: "receber", t: "Cobrança", icon: "cash-plus", cor: colors.success, on: () => onAbrir("fin", "receber") },
    ...(serv ? [{ k: "nota", t: "Emitir Nota", icon: "file-document-outline", cor: colors.brandPrimary, on: () => onAbrir("nfse") }] : []),
    { k: "despesa", t: "Despesa", icon: "credit-card-minus-outline", cor: colors.error, on: () => onAbrir("fin", "pagar") },
    est ? { k: "estoque", t: "Estoque", icon: "barcode-scan", cor: colors.warning, on: () => onAbrir("est") }
      : { k: "impostos", t: "Impostos", icon: "calendar-clock-outline", cor: colors.warning, on: () => onAbrir("imp") },
  ];
  const max = Math.max(1, ...d.semanas.flatMap((w: any) => [w.entradas, w.saidas]));
  const mes = MESES[Number(d.mes.slice(5)) - 1];
  const sobe = d.mov_mes >= 0;

  return (
    <View style={[s.root, wide && { maxWidth: "100%", alignSelf: "center", width: "100%" }]} testID="empresa-visao">
      <View style={s.topo}>
        <Text style={s.titulo}>Visão Geral</Text>
        <Pressable testID="visao-atualizar" onPress={load} accessibilityRole="button" accessibilityLabel="Atualizar" style={s.iconBtn} disabled={carregando}>
          {carregando ? <ActivityIndicator color={colors.muted} /> : <MaterialCommunityIcons name="refresh" size={22} color={colors.muted} />}
        </Pressable>
      </View>
      <Text style={s.sub}>{d.nome} · {mes}</Text>

      <Text style={s.h}>Saldo em Caixa</Text>
      <View style={s.card} testID="visao-saldo">
        <Text style={s.label}>Saldo Atual</Text>
        <Text style={[s.saldo, d.saldo < 0 && { color: colors.error }]}>{money(d.saldo)}</Text>
        <View style={[s.pill, { backgroundColor: sobe ? colors.brandTertiary : colors.surfaceTertiary }]}>
          <MaterialCommunityIcons name={sobe ? "arrow-up" : "arrow-down"} size={14} color={sobe ? colors.success : colors.error} />
          <Text style={[s.pillT, { color: sobe ? colors.success : colors.error }]}>
            {d.variacao_pct !== null ? `${d.variacao_pct > 0 ? "+" : ""}${String(d.variacao_pct).replace(".", ",")}% este mês` : `${sobe ? "+" : ""}${money(d.mov_mes)} este mês`}
          </Text>
        </View>
      </View>

      <Text style={s.h}>Ações Rápidas</Text>
      <View style={s.acoes}>
        {acoes.map((a) => (
          <Pressable key={a.k} testID={`visao-acao-${a.k}`} onPress={a.on} accessibilityRole="button" style={({ pressed }) => [s.acao, pressed && { opacity: 0.7 }]}>
            <MaterialCommunityIcons name={a.icon as any} size={26} color={a.cor} />
            <Text style={s.acaoT} numberOfLines={2}>{a.t}</Text>
          </Pressable>
        ))}
      </View>

      <View style={s.card} testID="visao-fluxo">
        <Text style={s.cardH}>Fluxo de Caixa</Text>
        <Text style={s.label}>Mensal · {mes}</Text>
        <View style={s.grafico}>
          {d.semanas.map((w: any) => (
            <View key={w.rotulo} style={s.semana}>
              <View style={s.barras}>
                <View style={[s.barra, { height: `${Math.max(2, (w.entradas / max) * 100)}%`, backgroundColor: colors.success }]} />
                <View style={[s.barra, { height: `${Math.max(2, (w.saidas / max) * 100)}%`, backgroundColor: colors.error }]} />
              </View>
              <Text style={s.label} numberOfLines={1}>{w.rotulo.replace("Semana", "Sem.")}</Text>
            </View>
          ))}
        </View>
        <View style={[s.row, { flexWrap: "wrap", gap: spacing.md }]}>
          <View style={s.row}><View style={[s.dot, { backgroundColor: colors.success }]} /><Text style={s.legenda}>Entradas ({money(d.entradas_mes)})</Text></View>
          <View style={s.row}><View style={[s.dot, { backgroundColor: colors.error }]} /><Text style={s.legenda}>Saídas ({money(d.saidas_mes)})</Text></View>
        </View>
      </View>

      <Text style={s.h}>Próximos Lançamentos</Text>
      <Text style={[s.label, { marginTop: -spacing.sm }]}>A Receber e A Pagar</Text>
      <View style={s.row}>
        {([["receber", "A Receber", "arrow-right", colors.brandPrimary], ["pagar", "A Pagar", "arrow-left", colors.error]] as const).map(([k, t, icon, cor]) => {
          const x = k === "receber" ? d.a_receber : d.a_pagar;
          return (
            <Pressable key={k} testID={`visao-${k}`} onPress={() => onAbrir("fin", k)} accessibilityRole="button" style={[s.card, { flex: 1 }]}>
              <View style={s.row}><MaterialCommunityIcons name={icon} size={18} color={cor} /><Text style={s.label}>{t}</Text></View>
              <Text style={s.valor} numberOfLines={1} adjustsFontSizeToFit>{money(x.total)}</Text>
              <Text style={s.label}>{x.qtd} pendente{x.qtd === 1 ? "" : "s"}{x.atrasados ? ` · ${x.atrasados} em atraso` : ""}</Text>
            </Pressable>
          );
        })}
      </View>

      <View style={[s.row, { justifyContent: "space-between" }]}>
        <Text style={s.h}>Últimas Transações</Text>
        <Pressable testID="visao-ver-todas" onPress={() => onAbrir("fin")} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Ver todas</Text></Pressable>
      </View>
      <View style={[s.card, { paddingVertical: spacing.xs, gap: 0 }]} testID="visao-ultimas">
        {d.ultimas.length ? d.ultimas.map((u: any, i: number) => (
          <View key={u.lanc_id} style={[s.trans, i > 0 && { borderTopWidth: 1, borderTopColor: colors.divider }]}>
            <MaterialCommunityIcons name={u.tipo === "receber" ? "currency-usd" : "file-document-outline"} size={24} color={colors.muted} />
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={s.transT} numberOfLines={1}>{u.descricao}</Text>
              <Text style={s.label}>{dataTxt(u.data)}{u.pago ? "" : " · em aberto"}</Text>
            </View>
            <Text style={[s.transV, { color: !u.pago ? colors.muted : u.tipo === "receber" ? colors.success : colors.error }]}>{u.tipo === "receber" ? "+" : "-"}{money(u.valor)}</Text>
          </View>
        )) : <Text style={[s.label, { paddingVertical: spacing.md }]}>Nenhum lançamento ainda. Use as ações rápidas para começar.</Text>}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  root: { gap: spacing.md },
  topo: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  titulo: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted, marginTop: -spacing.sm },
  iconBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  cardH: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.sm, color: colors.muted },
  saldo: { fontSize: 30, fontWeight: "800", color: colors.onSurface },
  pill: { flexDirection: "row", alignItems: "center", gap: 4, alignSelf: "flex-start", paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radius.pill },
  pillT: { fontSize: fontSize.sm, fontWeight: "700" },
  acoes: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  acao: { flexGrow: 1, flexBasis: "45%", minHeight: 76, alignItems: "center", justifyContent: "center", gap: 6, paddingHorizontal: 4, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  acaoT: { fontSize: 16, fontWeight: "700", color: colors.onSurface, textAlign: "center" },
  grafico: { flexDirection: "row", alignItems: "flex-end", gap: spacing.sm, height: 150, marginTop: spacing.sm },
  semana: { flex: 1, alignItems: "center", gap: 6, height: "100%" },
  barras: { flex: 1, flexDirection: "row", alignItems: "flex-end", gap: 6, width: "100%", justifyContent: "center", borderBottomWidth: 1, borderBottomColor: colors.divider },
  barra: { width: "34%", maxWidth: 26, borderTopLeftRadius: 4, borderTopRightRadius: 4 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  dot: { width: 10, height: 10, borderRadius: 5 },
  legenda: { fontSize: fontSize.sm, color: colors.onSurface },
  valor: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  trans: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, paddingVertical: spacing.sm },
  transT: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  transV: { fontSize: fontSize.base, fontWeight: "700" },
  err: { fontSize: fontSize.sm, color: colors.error },
});
