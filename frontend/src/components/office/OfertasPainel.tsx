import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, Text, View } from "react-native";
import { colors, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { compartilhar } from "@/src/utils/compartilhar";
import { cs, money } from "./crm/estilo";
import { Lampada } from "@/src/components/planejamento/PlanAjuda";
import { CombosOfertas } from "./CombosOfertas";

const PERIODOS: [number, string][] = [[7, "7 dias"], [30, "30 dias"], [90, "90 dias"]];

/** Ofertas da semana (texto pronto para o WhatsApp) e relatório do que cada promoção vendeu e lucrou. */
export function OfertasPainel({ versao, itens = [] }: { versao?: unknown; itens?: any[] }) {
  const [of, setOf] = useState<any>(null);
  const [rel, setRel] = useState<any>(null);
  const [dias, setDias] = useState(30);
  const [aba, setAba] = useState<"lista" | "rel" | "combo" | null>(null);
  const [acab, setAcab] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const carregar = useCallback(() => { api<any>("/office/gestao/ofertas").then(setOf).catch((e) => setMsg(msgErro(e))); }, []);
  useEffect(() => { carregar(); api<any>("/office/gestao/ofertas/acabando").then((r) => setAcab(r.itens || [])).catch(() => {}); }, [carregar, versao]);
  useEffect(() => { if (aba === "rel") { setRel(null); api<any>(`/office/gestao/ofertas/relatorio?dias=${dias}`).then(setRel).catch((e) => setMsg(msgErro(e))); } }, [aba, dias]);
  const whatsapp = async () => {
    if (!of?.texto) return;
    const url = `https://wa.me/?text=${encodeURIComponent(of.texto)}`;
    if (Platform.OS === "web") { Linking.openURL(url); return; }
    const r = await compartilhar(of.texto, "Ofertas da semana");
    if (r === "falhou") Linking.openURL(url);
  };
  const n = of?.ofertas?.length || 0;
  return (
    <View style={cs.card} testID="gest-ofertas">
      <Lampada texto="Cadastre a oferta em “Editar produto”: preço de oferta com validade e/ou leve e pague (ex.: leve 3 pague 2). O caixa aplica sozinho enquanto valer. Aqui você manda a lista aos clientes e vê quanto cada promoção vendeu. O lucro usa o custo do produto: cadastre o custo para ver." testID="gest-ofertas-lamp">
        <Text style={cs.label}>🏷 Ofertas {n ? `(${n} valendo hoje)` : ""}</Text>
      </Lampada>
      {acab.length ? (
        <View style={{ gap: 2, padding: spacing.sm, borderRadius: 8, borderWidth: 1, borderColor: colors.warning }} testID="gest-ofertas-acabando">
          <Text style={[cs.t, { color: colors.warning }]}>⚠ {acab.length} oferta(s) acabando</Text>
          {acab.map((x) => <Text key={x.item_id || x.combo_id} style={cs.p}>• {x.nome}: {x.motivos.join(" · ")}</Text>)}
        </View>
      ) : null}
      <View style={[cs.row, { flexWrap: "wrap" }]}>
        <Pressable testID="gest-ofertas-combos" onPress={() => setAba(aba === "combo" ? null : "combo")} style={[cs.chip, aba === "combo" && cs.chipOn]}><Text style={[cs.chipT, aba === "combo" && cs.chipTOn]}>Combos</Text></Pressable>
        <Pressable testID="gest-ofertas-lista" onPress={() => setAba(aba === "lista" ? null : "lista")} style={[cs.chip, aba === "lista" && cs.chipOn]}><Text style={[cs.chipT, aba === "lista" && cs.chipTOn]}>Ofertas da semana</Text></Pressable>
        <Pressable testID="gest-ofertas-rel" onPress={() => setAba(aba === "rel" ? null : "rel")} style={[cs.chip, aba === "rel" && cs.chipOn]}><Text style={[cs.chipT, aba === "rel" && cs.chipTOn]}>Relatório de ofertas</Text></Pressable>
      </View>
      {msg ? <Text style={cs.err}>{msg}</Text> : null}
      {aba === "combo" ? <CombosOfertas itens={itens} onMudou={carregar} /> : null}
      {aba === "lista" ? (!of ? <ActivityIndicator color={colors.brandPrimary} /> : !n ? <Text style={cs.p} testID="gest-ofertas-vazio">Nenhuma oferta valendo hoje.</Text> : (
        <View style={{ gap: spacing.xs }}>
          <Text style={[cs.p, { color: colors.onSurface }]} testID="gest-ofertas-texto">{of.texto.replace(/[*~]/g, "")}</Text>
          <Pressable testID="gest-ofertas-whatsapp" onPress={whatsapp} style={[cs.chip, cs.chipOn, { alignSelf: "flex-start" }]} accessibilityRole="button"><Text style={[cs.chipT, cs.chipTOn]}>Enviar pelo WhatsApp</Text></Pressable>
        </View>
      )) : null}
      {aba === "rel" ? (
        <View style={{ gap: spacing.xs }} testID="gest-ofertas-relatorio">
          <View style={[cs.row, { flexWrap: "wrap" }]}>
            {PERIODOS.map(([d, t]) => <Pressable key={d} testID={`gest-ofertas-dias-${d}`} onPress={() => setDias(d)} style={[cs.chip, dias === d && cs.chipOn]}><Text style={[cs.chipT, dias === d && cs.chipTOn]}>{t}</Text></Pressable>)}
          </View>
          {!rel ? <ActivityIndicator color={colors.brandPrimary} /> : !rel.itens.length ? <Text style={cs.p}>Nenhuma venda com oferta no período.</Text> : (<>
            {rel.itens.map((r: any) => (
              <View key={`${r.item_id}-${r.tipo}`} style={{ gap: 2, paddingVertical: spacing.xs, borderBottomWidth: 1, borderColor: colors.border }} testID="gest-ofertas-rel-item">
                <Text style={cs.t}>{r.nome} · {r.tipo}</Text>
                <Text style={cs.p}>{r.unidades} un em {r.vendas} venda(s) · vendeu {money(r.receita)} · desconto dado {money(r.desconto)}</Text>
                <Text style={[cs.p, { fontWeight: "700", color: r.lucro == null ? colors.muted : r.lucro >= 0 ? colors.success : colors.error }]}>{r.lucro == null ? "Lucro: cadastre o custo do produto" : `Lucro ${money(r.lucro)} (custo ${money(r.custo)})`}</Text>
              </View>
            ))}
            <Text style={[cs.t, { marginTop: spacing.xs }]} testID="gest-ofertas-rel-total">Total: vendeu {money(rel.total.receita)} · desconto {money(rel.total.desconto)} · lucro {money(rel.total.lucro)}</Text>
          </>)}
        </View>
      ) : null}
    </View>
  );
}
