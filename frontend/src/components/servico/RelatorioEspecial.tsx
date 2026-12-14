import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { CriteriosLista } from "./CriteriosLista";
import { LtcatCard } from "./LtcatCard";
import { Recolhivel } from "./Recolhivel";
import { RelatorioTopo } from "./RelatorioTopo";

const cor = (sit: string) => (sit === "Cumprido" ? colors.success : colors.error);
const corPoss = (p: string) => (p === "Possível" ? colors.success : p === "Possível em parte" ? colors.warning : colors.error);

/** Relatório padronizado do tempo especial: conclusão, pontos a favor, requisitos com base legal e Cumprido/Não Cumprido, períodos, pedidos e parecer. */
export function RelatorioEspecial({ r, testID }: { r: any; testID: string }) {
  const [verItens, setVerItens] = useState(false);
  const [verParecer, setVerParecer] = useState(false);
  const c = r.conclusao || {};
  return (
    <View style={{ gap: spacing.md }} testID={testID}>
      <RelatorioTopo testID={testID} titulo="Análise de Tempo Especial (PPP e LTCAT)" cliente={r.segurado || undefined} emitido={r.em}
        subtitulo="Exposição a agentes nocivos, enquadramento por categoria e conversão até 13/11/2019."
        linhaTempo={(r.periodos || []).slice(0, 5).map((p: any) => ({ periodo: `${String(p.inicio || "").slice(-4)}–${String(p.fim || "atual").slice(-4)}`, titulo: String(p.empresa || "").slice(0, 26), nota: p.situacao }))}
        pendencias={(r.itens || []).filter((x: any) => x.situacao !== "Cumprido").length}
        resumo={[{ rotulo: "Tempo especial reconhecível", valor: c.tempo_especial || "—" }, { rotulo: "Conclusão", valor: c.possibilidade || "—" },
                 ...(c.tempo_convertido ? [{ rotulo: "Convertido em comum (até 13/11/2019)", valor: c.tempo_convertido }] : []),
                 ...(r.itens?.length ? [{ rotulo: "Requisitos cumpridos", valor: `${r.cumpridos || 0} de ${r.itens.length}` }] : []),
                 ...(r.ltcat?.efeito ? [{ rotulo: "LTCAT", valor: r.ltcat.efeito }] : [])]} />
      <View style={[s.box, { borderColor: corPoss(c.possibilidade) }]} testID={`${testID}-conclusao`}>
        <Text style={s.cap}>Conclusão sobre o tempo especial</Text>
        <Text style={[s.h, { color: corPoss(c.possibilidade) }]}>{c.possibilidade}</Text>
        {c.tempo_especial ? <Text style={s.p}>Tempo especial reconhecível: <Text style={s.b}>{c.tempo_especial}</Text></Text> : null}
        {c.tempo_convertido ? <Text style={s.p}>Convertido em tempo comum (até 13/11/2019): <Text style={s.b}>{c.tempo_convertido}</Text></Text> : null}
        {c.fundamento ? <Text style={s.p}>{c.fundamento}</Text> : null}
        <Text style={s.small}>{r.cumpridos} requisito(s) cumprido(s) · {r.nao_cumpridos} não cumprido(s)</Text>
      </View>

      <LtcatCard l={r.ltcat} testID={`${testID}-ltcat`} />
      <CriteriosLista itens={r.criterios} testID={`${testID}-criterios`} />
      {r.pontos_favoraveis?.length ? (
        <Recolhivel titulo={`Pontos a favor do segurado (${r.pontos_favoraveis.length})`} testID={`${testID}-favoraveis`}>
          {r.pontos_favoraveis.map((x: string, i: number) => (
            <View key={i} style={s.row}><MaterialCommunityIcons name="check-circle-outline" size={18} color={colors.success} /><Text style={[s.p, { flex: 1 }]}>{x}</Text></View>
          ))}
        </Recolhivel>
      ) : null}

      <Pressable testID={`${testID}-ver-itens`} onPress={() => setVerItens(!verItens)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: verItens }}>
        <Text style={[s.t, { flex: 1 }]}>Requisitos conferidos ({r.itens?.length || 0})</Text>
        <MaterialCommunityIcons name={verItens ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {verItens ? r.itens?.map((x: any, i: number) => (
        <View key={i} style={s.item} testID={`${testID}-item-${i}`}>
          <View style={s.row}>
            <Text style={[s.b, { flex: 1 }]}>{x.requisito}</Text>
            <Text style={[s.pill, { color: cor(x.situacao), borderColor: cor(x.situacao) }]}>{x.situacao}</Text>
          </View>
          <Text style={s.small}>{x.documento}{x.base_legal ? ` · ${x.base_legal}` : ""}</Text>
          {x.detalhe ? <Text style={s.p}>{x.detalhe}</Text> : null}
          {x.favoravel ? <Text style={[s.p, { color: colors.success }]}>A favor: {x.favoravel}</Text> : null}
        </View>
      )) : null}

      {r.periodos?.length ? (
        <Recolhivel titulo={`Períodos analisados (${r.periodos.length})`} testID={`${testID}-periodos`}>
          {r.periodos.map((p: any, i: number) => (
            <View key={i} style={s.item}>
              <View style={s.row}>
                <Text style={[s.b, { flex: 1 }]}>{p.empresa || "Empresa"} · {p.inicio} a {p.fim || "atual"}</Text>
                <Text style={[s.pill, { color: cor(p.situacao), borderColor: cor(p.situacao) }]}>{p.situacao}</Text>
              </View>
              <Text style={s.small}>{[p.funcao, p.agente, p.enquadramento, p.base_legal].filter(Boolean).join(" · ")}</Text>
              {p.prova ? <Text style={s.p}>Prova: {p.prova}</Text> : null}
              {p.pendencia ? <Text style={[s.p, { color: colors.warning }]}>Falta: {p.pendencia}</Text> : null}
            </View>
          ))}
        </Recolhivel>
      ) : null}

      {c.proximos_passos?.length ? (
        <Recolhivel titulo={`Próximos passos (${c.proximos_passos.length})`} testID={`${testID}-proximos`}>{c.proximos_passos.map((x: string, i: number) => <Text key={i} style={s.p}>{i + 1}. {x}</Text>)}</Recolhivel>
      ) : null}
      {r.pedidos?.empresa?.length || r.pedidos?.inss?.length ? (
        <Recolhivel titulo="O que pedir (só o que melhora o seu resultado)" testID={`${testID}-pedidos`}>
          {r.pedidos.empresa?.length ? <Text style={s.b}>À empresa</Text> : null}
          {r.pedidos.empresa?.map((x: string, i: number) => <Text key={`e${i}`} style={s.p}>• {x}</Text>)}
          {r.pedidos.inss?.length ? <Text style={s.b}>Ao INSS</Text> : null}
          {r.pedidos.inss?.map((x: string, i: number) => <Text key={`i${i}`} style={s.p}>• {x}</Text>)}
        </Recolhivel>
      ) : null}

      {r.parecer ? (<>
        <Pressable testID={`${testID}-ver-parecer`} onPress={() => setVerParecer(!verParecer)} style={[s.cab, { borderColor: colors.brandPrimary }]} accessibilityRole="button" accessibilityState={{ expanded: verParecer }}>
          <MaterialCommunityIcons name="gavel" size={22} color={colors.brandPrimary} />
          <Text style={[s.t, { flex: 1, color: colors.brandPrimary }]}>{r.parecer.tipo === "tecnico" ? "Parecer técnico" : "Parecer jurídico (minuta para revisão)"}</Text>
          <MaterialCommunityIcons name={verParecer ? "chevron-up" : "chevron-down"} size={24} color={colors.brandPrimary} />
        </Pressable>
        {verParecer ? (
          <View style={s.box} testID={`${testID}-parecer`}>
            <Text style={[s.small, { color: colors.warning }]}>{r.parecer.aviso}</Text>
            <Text style={s.b}>Ementa</Text><Text selectable style={s.p}>{r.parecer.ementa}</Text>
            <Text style={s.b}>Relatório</Text><Text selectable style={s.p}>{r.parecer.relatorio}</Text>
            <Text style={s.b}>Fundamentação</Text>
            {r.parecer.fundamentacao?.map((x: string, i: number) => <Text key={i} selectable style={s.p}>{x}</Text>)}
            <Text style={s.b}>Conclusão</Text><Text selectable style={s.p}>{r.parecer.conclusao}</Text>
            {r.parecer.ressalvas?.length ? <><Text style={s.b}>{r.parecer.tipo === "tecnico" ? "Pontos a conferir" : "Conferir antes de assinar"}</Text>{r.parecer.ressalvas.map((x: string, i: number) => <Text key={i} style={s.p}>• {x}</Text>)}</> : null}
          </View>
        ) : null}
      </>) : null}
      <Text style={s.small}>{r.aviso}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  item: { gap: 4, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  row: { flexDirection: "row", alignItems: "flex-start", gap: spacing.sm },
  cap: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  h: { fontSize: 22, fontWeight: "800" },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: 15, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  pill: { fontSize: 13, fontWeight: "800", borderWidth: 1, borderRadius: 12, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
});
