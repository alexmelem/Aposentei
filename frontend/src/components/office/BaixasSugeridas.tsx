import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const br = (i?: string) => (i ? i.slice(0, 10).split("-").reverse().join("/") : "");

/** Baixa por CPF/CNPJ: pagamentos da Conta Digital e do extrato que batem com o cadastro do cliente.
 * Todos aparecem juntos, mas cada um só é baixado se o usuário autorizar aquele item. */
export function BaixasSugeridas({ onMudou }: { onMudou?: () => void }) {
  const [itens, setItens] = useState<any[] | null>(null);
  const [aut, setAut] = useState<Record<string, boolean | undefined>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => api<any>("/office/financeiro/baixas-sugeridas").then((r) => setItens(r.itens)).catch(() => setItens([])), []);
  useEffect(() => { load(); }, [load]);
  if (itens === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!itens.length) return null;
  const decididos = itens.filter((x) => aut[x.sug_id] !== undefined);
  const nAut = decididos.filter((x) => aut[x.sug_id]).length;
  const confirmar = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/financeiro/baixas-sugeridas/confirmar", { method: "POST", body: JSON.stringify({ itens: decididos.map((x) => ({ sug_id: x.sug_id, autorizado: !!aut[x.sug_id] })) }) });
      setMsg({ ok: true, t: `${r.parcelas_baixadas} parcela(s) baixada(s)${r.recusadas ? ` · ${r.recusadas} recusada(s)` : ""}${r.ignoradas ? ` · ${r.ignoradas} já não conferia(m)` : ""}.` });
      setItens(r.itens); setAut({}); onMudou?.();
    } catch (e) { setMsg({ ok: false, t: msgErro(e) }); } finally { setBusy(false); }
  };
  const marcar = (id: string, v: boolean) => setAut((a) => ({ ...a, [id]: a[id] === v ? undefined : v }));
  return (
    <View style={s.card} testID="baixas-doc">
      <Text style={s.h}>Pagamentos identificados pelo CPF/CNPJ ({itens.length})</Text>
      <Text style={s.p}>Recebimentos da Conta Digital e do extrato com o documento de um cliente cadastrado. Confira cada um e autorize a baixa; nada é baixado sem a sua autorização.</Text>
      <View style={s.row}>
        <Pressable onPress={() => setAut(Object.fromEntries(itens.map((x) => [x.sug_id, true])))} style={s.mini} testID="baixas-doc-todos" accessibilityRole="button"><Text style={s.miniT}>Autorizar todos</Text></Pressable>
        <Pressable onPress={() => setAut({})} style={s.mini} testID="baixas-doc-limpar" accessibilityRole="button"><Text style={s.miniT}>Limpar escolhas</Text></Pressable>
      </View>
      {itens.map((x) => { const v = aut[x.sug_id]; return (
        <View key={x.sug_id} style={[s.item, v === true && { borderColor: colors.success }, v === false && { borderColor: colors.error }]} testID={`baixas-doc-item-${x.sug_id}`}>
          <Text style={s.t}>{x.cliente} · {x.doc}</Text>
          <Text style={s.p}>{x.origem} · {br(x.data)} · recebido {brl(x.valor)}{x.pagador && x.pagador !== x.cliente ? ` · pagador: ${x.pagador}` : ""}</Text>
          {x.parcelas.map((p: any) => <Text key={p.lanc_id} style={s.p}>→ {p.descricao} · vence {br(p.vencimento)} · {brl(p.valor)}</Text>)}
          {x.confere !== "exato" ? <Text style={[s.p, { color: colors.warning, fontWeight: "700" }]}>Atenção: o valor recebido ({brl(x.valor)}) não fecha com a parcela ({brl(x.total_parcelas)}).</Text> : null}
          <View style={s.row}>
            <Pressable onPress={() => marcar(x.sug_id, true)} style={[s.op, v === true && { backgroundColor: colors.success, borderColor: colors.success }]} testID={`baixas-doc-aut-${x.sug_id}`} accessibilityRole="radio" accessibilityState={{ checked: v === true }}>
              <Text style={[s.opT, v === true && { color: colors.onBrandPrimary }]}>Autorizar baixa</Text>
            </Pressable>
            <Pressable onPress={() => marcar(x.sug_id, false)} style={[s.op, v === false && { backgroundColor: colors.error, borderColor: colors.error }]} testID={`baixas-doc-rec-${x.sug_id}`} accessibilityRole="radio" accessibilityState={{ checked: v === false }}>
              <Text style={[s.opT, v === false && { color: colors.onBrandPrimary }]}>Não é deste cliente</Text>
            </Pressable>
          </View>
        </View>); })}
      <Pressable disabled={!decididos.length || busy} onPress={confirmar} style={[s.bt, (!decididos.length || busy) && { opacity: 0.5 }]} testID="baixas-doc-confirmar" accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btT}>Confirmar ({nAut} baixa{nAut === 1 ? "" : "s"}{decididos.length - nAut ? `, ${decididos.length - nAut} recusa(s)` : ""})</Text>}
      </Pressable>
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="baixas-doc-msg">{msg.t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  item: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.border },
  mini: { minHeight: 40, paddingHorizontal: spacing.sm, justifyContent: "center", borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  miniT: { fontSize: 12, fontWeight: "700", color: colors.onSurface },
  op: { minHeight: 44, paddingHorizontal: spacing.md, justifyContent: "center", borderRadius: radius.sm, borderWidth: 1.5, borderColor: colors.border },
  opT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
