import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const ST: Record<string, [string, string]> = { pago: ["Pago", colors.success], a_confirmar: ["Confirmar", colors.warning], automatico: ["Sai sozinho", colors.brandPrimary],
  aguardando_folha: ["Feche a folha", colors.warning], falhou: ["Falhou", colors.error] };
const mesDe = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;

/** Agenda de pagamentos: salários e fornecedores que saem da Conta Digital no mês, num calendário com o total e o saldo. */
export default function AgendaPagamentos() {
  const router = useRouter();
  const [mes, setMes] = useState(mesDe(new Date()));
  const [d, setD] = useState<any>(null);
  const [dia, setDia] = useState<number | null>(null);
  const load = useCallback(() => { setD(null); api<any>(`/office/agenda-pagamentos?mes=${mes}`).then(setD).catch((e) => setD({ erro: msgErro(e, "Sem acesso à agenda de pagamentos. Peça ao dono do escritório para liberar o Financeiro.") })); }, [mes]);
  useEffect(() => { load(); }, [load]);
  const [a, m] = [Number(mes.slice(0, 4)), Number(mes.slice(5))];
  const mudar = (n: number) => { setDia(null); setMes(mesDe(new Date(a, m - 1 + n, 1))); };
  const primeiro = new Date(a, m - 1, 1).getDay();
  const dias = new Date(a, m, 0).getDate();
  const porDia: Record<number, any[]> = {};
  (d?.itens || []).forEach((x: any) => { const k = Number(x.data.slice(8, 10)); (porDia[k] = porDia[k] || []).push(x); });
  const lista = (d?.itens || []).filter((x: any) => !dia || Number(x.data.slice(8, 10)) === dia);
  return (
    <View style={s.root}>
      <ScreenHeader title="Agenda de pagamentos" />
      <ScrollView contentContainerStyle={s.scroll} testID="agenda-pagamentos">
        <View style={s.nav}>
          <Pressable testID="agp-anterior" onPress={() => mudar(-1)} style={s.navB} accessibilityLabel="Mês anterior"><MaterialCommunityIcons name="chevron-left" size={28} color={colors.onSurface} /></Pressable>
          <Text style={s.h} testID="agp-mes">{MESES[m - 1]} de {a}</Text>
          <Pressable testID="agp-proximo" onPress={() => mudar(1)} style={s.navB} accessibilityLabel="Próximo mês"><MaterialCommunityIcons name="chevron-right" size={28} color={colors.onSurface} /></Pressable>
        </View>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err}>{d.erro}</Text> : (<>
          <View style={s.resumo}>
            <View style={s.box}><Text style={s.p}>A sair</Text><Text style={s.v} numberOfLines={1} adjustsFontSizeToFit testID="agp-a-sair">{brl(d.a_sair)}</Text></View>
            <View style={s.box}><Text style={s.p}>Já pago</Text><Text style={[s.v, { color: colors.success }]} numberOfLines={1} adjustsFontSizeToFit>{brl(d.pago)}</Text></View>
            <View style={s.box}><Text style={s.p}>Saldo hoje</Text><Text style={[s.v, d.saldo != null && d.saldo < d.a_sair ? { color: colors.error } : null]} numberOfLines={1} adjustsFontSizeToFit>{d.saldo == null ? "—" : brl(d.saldo)}</Text></View>
          </View>
          {d.saldo != null && d.saldo < d.a_sair ? <Text style={[s.p, { color: colors.error, fontWeight: "700" }]} testID="agp-alerta">O saldo não cobre tudo o que sai no mês. Deposite antes das datas.</Text> : null}
          <View style={s.card}>
            <View style={s.semana}>{["D", "S", "T", "Q", "Q", "S", "S"].map((x, i) => <Text key={i} style={s.sem}>{x}</Text>)}</View>
            <View style={s.grade}>
              {Array.from({ length: primeiro }).map((_, i) => <View key={`v${i}`} style={s.cel} />)}
              {Array.from({ length: dias }).map((_, i) => { const n = i + 1; const it = porDia[n]; const on = dia === n; return (
                <Pressable key={n} testID={`agp-dia-${n}`} onPress={() => setDia(on ? null : n)} style={[s.cel, on && s.celOn]} accessibilityRole="button" accessibilityLabel={`Dia ${n}${it ? `, ${it.length} pagamento(s)` : ""}`}>
                  <Text style={[s.num, on && { color: colors.onBrandPrimary }]}>{n}</Text>
                  {it ? <View style={s.pontos}>{it.slice(0, 3).map((x, j) => <View key={j} style={[s.ponto, { backgroundColor: x.tipo === "salarios" ? colors.brandPrimary : colors.warning }]} />)}</View> : null}
                </Pressable>); })}
            </View>
            <View style={s.leg}><View style={[s.ponto, { backgroundColor: colors.brandPrimary }]} /><Text style={s.p}>Salários</Text><View style={[s.ponto, { backgroundColor: colors.warning }]} /><Text style={s.p}>Fornecedores</Text></View>
          </View>
          <View style={s.card}>
            <Text style={s.h}>{dia ? `Dia ${dia}` : "Todos os pagamentos do mês"}</Text>
            {!lista.length ? <Text style={s.p}>Nada programado{dia ? " neste dia" : " neste mês"}.</Text> : lista.map((x: any, i: number) => (
              <Pressable key={i} testID={`agp-item-${i}`} onPress={() => x.tipo === "fornecedor" && x.status !== "pago" ? router.push("/fornecedores" as any) : undefined} style={s.item}>
                <MaterialCommunityIcons name={x.tipo === "salarios" ? "account-cash-outline" : "truck-outline"} size={24} color={colors.brandPrimary} />
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={s.t} numberOfLines={1}>{x.titulo}</Text>
                  <Text style={s.p} numberOfLines={2}>{x.data.slice(8, 10)}/{x.data.slice(5, 7)} · {x.detalhe}</Text>
                </View>
                <View style={{ alignItems: "flex-end" }}>
                  <Text style={s.t}>{x.valor == null ? "—" : brl(x.valor)}</Text>
                  <Text style={[s.tag, { color: (ST[x.status] || ST.a_confirmar)[1] }]}>{(ST[x.status] || ST.a_confirmar)[0]}</Text>
                </View>
              </Pressable>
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
  v: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  semana: { flexDirection: "row" },
  sem: { width: `${100 / 7}%`, textAlign: "center", fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  grade: { flexDirection: "row", flexWrap: "wrap" },
  cel: { width: `${100 / 7}%`, minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.sm },
  celOn: { backgroundColor: colors.brandPrimary },
  num: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "600" },
  pontos: { flexDirection: "row", gap: 2, marginTop: 2 },
  ponto: { width: 6, height: 6, borderRadius: 3 },
  leg: { flexDirection: "row", alignItems: "center", gap: spacing.xs, marginTop: spacing.xs },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, borderTopWidth: 1, borderTopColor: colors.divider, paddingVertical: spacing.xs },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  tag: { fontSize: fontSize.sm, fontWeight: "800" },
  err: { color: colors.error, fontWeight: "700" },
});
