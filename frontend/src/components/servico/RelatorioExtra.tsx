import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PassosMarcaveis } from "./PassosMarcaveis";
import { Recolhivel } from "./Recolhivel";
import { RelatorioTopo } from "./RelatorioTopo";
import { Balao } from "./Balao";

/** Partes do relatório que deixam o caso direcionado: resumo simples, tempo, cenários e plano de ação em ordem. */
export function RelatorioExtra({ r, confId }: { r: any; confId?: string }) {
  if (!r?.resumo_cliente && !r?.tempo && !r?.cenarios?.length && !r?.plano_acao?.length && !r?.itens?.length) return null;
  const tp = r.tempo || {};
  return (
    <View style={{ gap: spacing.sm }} testID="relatorio-extra">
      <RelatorioTopo testID="relatorio-extra" titulo="Conferência do CNIS / PPP" rid={confId}
        pendencias={(r.itens || []).filter((x: any) => !String(x.situacao || "").toLowerCase().startsWith("cumprido")).length}
        resumo={[...(r.tempo?.reconhecido ? [{ rotulo: "Tempo que conta", valor: String(r.tempo.reconhecido) }] : []), ...(r.tempo?.regra_mais_proxima ? [{ rotulo: "Regra mais próxima", valor: String(r.tempo.regra_mais_proxima) }] : []),
                 ...(r.tempo?.falta ? [{ rotulo: "O que falta", valor: String(r.tempo.falta) }] : [])]} />
      {r.resumo_cliente ? <Balao titulo="Em poucas palavras" icone="text-box-outline" texto={r.resumo_cliente} testID="relatorio-resumo" /> : null}
      {tp.reconhecido || tp.falta ? (
        <Recolhivel titulo="Seu tempo hoje" resumo={tp.reconhecido ? `Tempo que conta: ${tp.reconhecido}` : undefined} testID="relatorio-tempo">
          {[["Tempo que conta", tp.reconhecido], ["Carência", tp.carencia], ["Regra mais próxima", tp.regra_mais_proxima], ["O que falta", tp.falta]].filter(([, v]) => v).map(([k, v]) => (
            <View key={k} style={s.linha}><Text style={s.k}>{k}</Text><Text style={s.v}>{v}</Text></View>
          ))}
        </Recolhivel>
      ) : null}
      {r.cenarios?.length ? (
        <Recolhivel titulo={`Cenários (${r.cenarios.length})`} testID="relatorio-cenarios">
          {r.cenarios.map((c: any, i: number) => <View key={i} style={s.linha}><Text style={s.k}>{c.nome}</Text><Text style={s.v}>{c.resultado}</Text></View>)}
        </Recolhivel>
      ) : null}
      {r.plano_acao?.length ? (
        <PassosMarcaveis refId={confId ? `conf:${confId}` : undefined} titulo="Conferência do CNIS/PPP" url="/conferencia" testID="relatorio-plano"
          passos={r.plano_acao.map((p: any) => ({ titulo: p.passo, texto: [p.onde, p.prazo].filter(Boolean).join(" · "), extra: p.por_que }))} />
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
