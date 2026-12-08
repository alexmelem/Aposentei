import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Partes do relatório que deixam o caso direcionado: resumo simples, tempo, cenários e plano de ação em ordem. */
export function RelatorioExtra({ r }: { r: any }) {
  if (!r?.resumo_cliente && !r?.tempo && !r?.cenarios?.length && !r?.plano_acao?.length) return null;
  const tp = r.tempo || {};
  return (
    <View style={{ gap: spacing.sm }} testID="relatorio-extra">
      {r.resumo_cliente ? <View style={s.box} testID="relatorio-resumo"><Text style={s.h}>Em poucas palavras</Text><Text style={s.t}>{r.resumo_cliente}</Text></View> : null}
      {tp.reconhecido || tp.falta ? (
        <View style={s.box} testID="relatorio-tempo">
          <Text style={s.h}>Seu tempo hoje</Text>
          {[["Tempo que conta", tp.reconhecido], ["Carência", tp.carencia], ["Regra mais próxima", tp.regra_mais_proxima], ["O que falta", tp.falta]].filter(([, v]) => v).map(([k, v]) => (
            <View key={k} style={s.linha}><Text style={s.k}>{k}</Text><Text style={s.v}>{v}</Text></View>
          ))}
        </View>
      ) : null}
      {r.cenarios?.length ? (
        <View style={s.box} testID="relatorio-cenarios">
          <Text style={s.h}>Cenários</Text>
          {r.cenarios.map((c: any, i: number) => <View key={i} style={s.linha}><Text style={s.k}>{c.nome}</Text><Text style={s.v}>{c.resultado}</Text></View>)}
        </View>
      ) : null}
      {r.plano_acao?.length ? (
        <View style={[s.box, { borderColor: colors.brandPrimary }]} testID="relatorio-plano">
          <Text style={s.h}>Passo a passo de aplicação</Text>
          {r.plano_acao.map((p: any, i: number) => (
            <View key={i} style={s.passo} testID={`relatorio-passo-${i}`}>
              <View style={s.num}><Text style={s.numT}>{i + 1}</Text></View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={[s.t, { fontWeight: "800" }]}>{p.passo}</Text>
                <Text style={s.small}>{[p.onde, p.prazo].filter(Boolean).join(" · ")}</Text>
                {p.por_que ? <Text style={s.small}>{p.por_que}</Text> : null}
              </View>
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, paddingVertical: 4, borderBottomWidth: 1, borderBottomColor: colors.divider },
  k: { flexBasis: 140, flexGrow: 1, fontSize: fontSize.sm, color: colors.muted },
  v: { flexBasis: 160, flexGrow: 2, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  passo: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  num: { width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { color: colors.onBrandPrimary, fontWeight: "800" },
});
