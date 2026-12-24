import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { Dica } from "@/src/components/ui/Dica";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { money } from "@/src/components/office/crm/estilo";
import { VendaAcoes } from "@/src/components/pdv/VendaAcoes";

const NOME: Record<string, string> = { dinheiro: "Dinheiro", pix: "Pix", credito: "Crédito", debito: "Débito", crediario: "Crediário" };
const cupom = (v: any) => `Venda nº ${v.numero} · ${v.em}\n${v.itens.map((i: any) => `${i.qtd} x ${i.nome} — ${money(i.subtotal)}`).join("\n")}${v.desconto ? `\nDesconto: -${money(v.desconto)}` : ""}\nTotal: ${money(v.total)}\n${v.pagamentos.map((p: any) => `${NOME[p.forma]}: ${money(p.valor)}`).join("\n")}${v.troco ? `\nTroco: ${money(v.troco)}` : ""}`;
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** Vendas do dia no PDV: total, quanto entrou em cada forma de pagamento e cada venda. */
export default function PdvVendas() {
  const [dia, setDia] = useState(new Date());
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const recarregar = useCallback(() => { api<any>(`/office/pdv/vendas?dia=${iso(dia)}`).then(setD).catch((e) => setErr(msgErro(e))); }, [dia]);
  useFocusEffect(useCallback(() => { setD(null); recarregar(); }, [recarregar]));
  const mudar = (n: number) => setDia(new Date(dia.getFullYear(), dia.getMonth(), dia.getDate() + n));
  return (
    <View style={s.root}>
      <ScreenHeader title="Vendas do dia" />
      <ScrollView contentContainerStyle={s.body}>
        <Dica rotulo="O que dá para fazer aqui" testID="vd-dica" t="Toque numa venda para imprimir o cupom (58 ou 80 mm), emitir a NFC-e, mandar o comprovante pelo WhatsApp do cliente ou desfazer a venda. Com NFC-e, o cancelamento vai à SEFAZ em até 30 minutos depois da emissão e já devolve o estoque, o caixa e o Financeiro." />
        <View style={s.row}>
          <Pressable testID="vd-anterior" onPress={() => mudar(-1)} style={s.btn}><Text style={s.btnT}>‹ Dia anterior</Text></Pressable>
          <Text style={[s.h, { flex: 1, textAlign: "center" }]}>{dia.toLocaleDateString("pt-BR")}</Text>
          <Pressable testID="vd-proximo" disabled={iso(dia) >= iso(new Date())} onPress={() => mudar(1)} style={[s.btn, iso(dia) >= iso(new Date()) && { opacity: 0.4 }]}><Text style={s.btnT}>Próximo ›</Text></Pressable>
        </View>
        {err ? <Text style={s.err}>{err}</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="vd-resumo">
            <Text style={s.big}>{money(d.total)}</Text>
            <Text style={s.p}>{d.quantidade} venda(s){d.canceladas ? ` · ${d.canceladas} cancelada(s)` : ""}</Text>
            {Object.entries(d.por_forma).filter(([, v]: any) => v).map(([k, v]: any) => <Text key={k} style={s.t}>{NOME[k]}: {money(v)}</Text>)}
          </View>
          {!d.vendas.length ? <Text style={[s.p, { textAlign: "center", paddingVertical: spacing.lg }]} testID="vd-vazio">Nenhuma venda neste dia. Use ‹ Dia anterior para ver outros dias ou volte ao caixa para vender.</Text> : d.vendas.map((v: any) => (
            <View key={v.venda_id} style={s.card} testID={`vd-${v.venda_id}`}>
              <Text style={s.t}>Nº {v.numero} · {v.em} · {money(v.total)}</Text>
              <Text style={s.p}>{v.itens.map((i: any) => `${i.qtd} ${i.nome}`).join(", ")}</Text>
              <Text style={s.p}>{v.pagamentos.map((p: any) => `${NOME[p.forma]} ${money(p.valor)}`).join(" + ")}{v.troco ? ` · troco ${money(v.troco)}` : ""}</Text>
              {v.cancelada ? null : <Pressable testID={`vd-compartilhar-${v.venda_id}`} onPress={() => Share.share({ message: cupom(v) }).catch(() => {})} style={[s.btn, { alignSelf: "flex-start" }]}>
                <Text style={s.btnT}>Compartilhar comprovante</Text>
              </Pressable>}
              <VendaAcoes venda={v} comprovante={cupom(v)} onMudou={recarregar} />
            </View>
          ))}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, maxWidth: "100%", width: "100%", alignSelf: "center" },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.divider, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  big: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  err: { fontSize: fontSize.sm, color: colors.error, fontWeight: "700" },
  btn: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
