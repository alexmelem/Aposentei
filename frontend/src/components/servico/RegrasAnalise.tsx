import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Item = { rotulo: string; tem: string; precisa: string; ok: boolean; pct: number; falta?: string; artigo?: string };
type Regra = { regra: string; cumpre: boolean; quando: string; valor: number; itens: Item[]; falta: string[]; artigo?: string; nao_cumpridos?: string[]; media_texto?: string; percentual?: number | null; fator?: number | null };
const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const pctRegra = (x: Regra) => (x.cumpre ? 100 : Math.min(...(x.itens.length ? x.itens.map((i) => i.pct) : [0])));

/** Todas as regras analisadas: barra de cada regra (cumpre ou quanto já tem) e, ao tocar, o que falta em cada requisito. */
export function RegrasAnalise({ regras, testID = "regras-analise" }: { regras: Regra[]; testID?: string }) {
  const [aberta, setAberta] = useState<number | null>(null);
  const [ver, setVer] = useState(false);
  if (!regras?.length) return null;
  const ok = regras.filter((x) => x.cumpre).length;
  return (
    <View style={s.card} testID={testID}>
      <Pressable testID={`${testID}-toggle`} onPress={() => setVer(!ver)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: ver }}>
        <Text style={[s.t, { flex: 1 }]} accessibilityRole="header">Todas as regras analisadas</Text>
        <MaterialCommunityIcons name={ver ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
      </Pressable>
      <Text style={s.small}>{ok} de {regras.length} regra(s) cumprida(s) hoje. {ver ? "Toque numa regra para ver o que falta." : "Toque no título para ver cada regra."}</Text>
      {ver ? regras.map((x, i) => {
        const pc = pctRegra(x);
        const open = aberta === i;
        return (
          <View key={`${x.regra}-${i}`} style={s.item}>
            <Pressable onPress={() => setAberta(open ? null : i)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: open }} testID={`${testID}-${i}`}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.rot}>{x.regra}</Text>
                <Text style={s.small}>{x.quando}</Text>
                {x.artigo ? <Text style={s.small} testID={`${testID}-${i}-artigo`}>Base legal: {x.artigo}</Text> : null}
              </View>
              <View style={[s.selo, { backgroundColor: x.cumpre ? colors.reportOk : colors.reportAccent }]}>
                <Text style={[s.seloT, { color: x.cumpre ? colors.onReportOk : colors.onReportAccent }]}>{x.cumpre ? "✓ Cumpre" : `${pc}%`}</Text>
              </View>
              <MaterialCommunityIcons name={open ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
            </Pressable>
            <View style={s.trilho}><View style={[s.barra, { width: `${Math.max(4, pc)}%`, backgroundColor: x.cumpre ? colors.success : colors.reportValue }]} /></View>
            {x.media_texto ? (
              <View style={s.media} testID={`${testID}-${i}-media`}>
                <Text style={s.small}><Text style={s.b}>Média usada: </Text>{x.media_texto}</Text>
                <Text style={s.small}><Text style={s.b}>Valor: </Text>{x.valor ? `${brl(x.valor)} por mês` : "pelo fator previdenciário"}{x.percentual != null ? ` · ${x.percentual}%${x.fator ? ` (fator ${x.fator})` : ""}` : ""}</Text>
              </View>
            ) : null}
            {x.nao_cumpridos?.length ? <Text style={[s.small, { color: colors.error }]} testID={`${testID}-${i}-nao`}><Text style={{ fontWeight: "800" }}>Não cumprido: </Text>{x.nao_cumpridos.join("; ")}</Text>
              : !open && x.falta?.length ? <Text style={[s.small, { color: colors.warning }]}>Falta: {x.falta.join(" · ")}</Text> : null}
            {open ? x.itens.map((it) => (
              <View key={it.rotulo} style={{ gap: 4 }} testID={`${testID}-${i}-${it.rotulo}`}>
                <View style={s.linha}>
                  <MaterialCommunityIcons name={it.ok ? "check-circle" : "alert-circle-outline"} size={18} color={it.ok ? colors.success : colors.warning} />
                  <Text style={s.req}>{it.rotulo}</Text>
                  <Text style={[s.st, { color: it.ok ? colors.success : colors.warning }]}>{it.ok ? "cumprido" : `falta ${it.falta || ""}`}</Text>
                </View>
                <View style={s.trilhoP}><View style={[s.barraP, { width: `${Math.max(4, it.pct)}%`, backgroundColor: it.ok ? colors.success : colors.reportDate }]} /></View>
                <Text style={s.small}>Tem: {it.tem} · Precisa: {it.precisa}{it.artigo ? ` · ${it.artigo}` : ""}</Text>
              </View>
            )) : null}
          </View>
        );
      }) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.reportValue, backgroundColor: colors.surface },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  item: { gap: 6, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48 },
  rot: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  selo: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.sm },
  seloT: { fontSize: fontSize.sm, fontWeight: "800" },
  trilho: { height: 10, borderRadius: 5, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barra: { height: 10, borderRadius: 5 },
  linha: { flexDirection: "row", alignItems: "center", gap: 6 },
  req: { flex: 1, fontSize: 15, fontWeight: "700", color: colors.onSurface },
  st: { fontSize: fontSize.sm, fontWeight: "800" },
  media: { gap: 2, padding: spacing.xs, borderRadius: radius.sm, backgroundColor: colors.reportBg },
  b: { fontWeight: "800", color: colors.onSurface },
  trilhoP: { height: 6, borderRadius: 3, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barraP: { height: 6, borderRadius: 3 },
});
