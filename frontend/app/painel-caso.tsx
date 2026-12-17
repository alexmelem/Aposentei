import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { brl } from "@/src/components/SalariosContribuicao";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";

type Ben = { regra: string; valor: number | null; fundamento: string };
type Painel = {
  tempo: { texto: string }; carencia: number; salarios: { competencias: number; media: number; corrigida: boolean; dib: string };
  melhor: Ben | null; cumpridas: Ben[]; quando: string; primeira: { mes: string; valor: number | null } | null;
  outros: { beneficio: string; valor: number; cumpre: boolean; duracao?: string }[];
  pedido: { servico: string; passos: { titulo: string; texto: string }[]; checklist: { documento: string; enviado: boolean; tipos: string[] }[] }; pendencias: string[];
};

/** Painel do caso: tempo, salários, melhor regra, benefícios, melhor data e o passo a passo do pedido no Meu INSS. */
export default function PainelCaso() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const id = caso || "meu-caso";
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<Painel | null>(null);
  const [erro, setErro] = useState("");
  const carregar = useCallback(() => { api<Painel>(`/casos/${encodeURIComponent(id)}/painel`).then(setD).catch((e) => setErro(String(e?.message || e))); }, [id]);
  useEffect(carregar, [carregar]);
  const ir = (p: string) => router.push({ pathname: p, params: { caso: id } } as never);
  return (
    <View style={s.tela}>
      <ScreenHeader title="Painel do caso" />
      <ScrollView contentContainerStyle={[s.wrap, { paddingBottom: insets.bottom + spacing.xl }]}>
        {!d ? (erro ? <Text style={s.erro}>{erro}</Text> : <ActivityIndicator color={colors.brandPrimary} />) : (
          <>
            {d.pendencias.length ? <Text style={s.dica} testID="painel-pendencias">💡 Para um resultado completo: {d.pendencias.join("; ")}.</Text> : null}
            <View style={[s.card, s.destaque]} testID="painel-melhor">
              <Text style={s.cardT}>Melhor regra hoje</Text>
              <Text style={s.cardV}>{d.melhor ? d.melhor.regra : "Ainda não cumpre nenhuma regra"}</Text>
              <Text style={s.p}>{d.melhor ? `${brl(d.melhor.valor || 0)} por mês · pedir: ${d.quando}` : d.primeira ? `Primeira chance em ${d.primeira.mes}: ${brl(d.primeira.valor || 0)}` : "Revise os períodos e os salários."}</Text>
            </View>
            <View style={s.linha}>
              <Pressable style={[s.card, s.cardLinha]} onPress={() => ir("/periodos")} testID="painel-tempo"><Text style={s.cardT}>Tempo de contribuição</Text><Text style={s.val}>{d.tempo.texto}</Text><Text style={s.p}>{d.carencia} contribuições · abrir →</Text></Pressable>
              <Pressable style={[s.card, s.cardLinha]} onPress={() => ir("/salarios")} testID="painel-salarios"><Text style={s.cardT}>Salários</Text><Text style={s.val}>{brl(d.salarios.media)}</Text><Text style={s.p}>{d.salarios.competencias} competências · {d.salarios.corrigida ? "média corrigida" : "sem correção"} · abrir →</Text></Pressable>
            </View>
            <View style={s.linha}>
              <Pressable style={[s.card, s.cardLinha]} onPress={() => ir("/planejamento")} testID="painel-planejamento"><Text style={s.cardT}>Planejamento</Text><Text style={s.p}>Quando vai se aposentar, valor e quanto contribuir em cada cenário · abrir →</Text></Pressable>
              <Pressable style={[s.card, s.cardLinha]} onPress={() => ir("/bpc")} testID="painel-bpc"><Text style={s.cardT}>BPC/LOAS</Text><Text style={s.p}>Renda da família, CadÚnico, gastos e relatório social · abrir →</Text></Pressable>
            </View>
            {d.cumpridas.length > 1 ? (
              <View style={s.card} testID="painel-cumpridas">
                <Text style={s.cardT}>Regras cumpridas</Text>
                {d.cumpridas.map((x) => <Text key={x.regra} style={s.item}>✓ {x.regra}: {brl(x.valor || 0)}</Text>)}
              </View>
            ) : null}
            <View style={s.card} testID="painel-outros">
              <Text style={s.cardT}>Outros benefícios</Text>
              {d.outros.map((o) => <Text key={o.beneficio} style={s.item}>{o.cumpre ? "✓" : "○"} {o.beneficio}: {brl(o.valor)}{o.duracao ? ` · ${o.duracao}` : ""}</Text>)}
            </View>
            <View style={s.card} testID="painel-pedido">
              <Text style={s.cardT}>Pedido guiado no Meu INSS</Text>
              <Text style={s.val}>{d.pedido.servico}</Text>
              {d.pedido.passos.map((p, i) => (
                <View key={p.titulo} style={s.passo} testID={`painel-passo-${i + 1}`}>
                  <Text style={s.num}>{i + 1}</Text>
                  <View style={{ flex: 1 }}><Text style={s.lab}>{p.titulo}</Text><Text style={s.p}>{p.texto}</Text></View>
                </View>
              ))}
              <View style={s.check} testID="painel-checklist">
                <Text style={s.lab}>Documentos: {d.pedido.checklist.filter((c) => c.enviado).length} de {d.pedido.checklist.length} já no app</Text>
                {d.pedido.checklist.map((c, i) => (
                  <View key={c.documento} style={{ gap: spacing.xs }}>
                    <View style={s.checkLin} testID={`painel-doc-${i + 1}`}>
                      <Text style={[s.checkIc, { color: c.enviado ? colors.success : colors.warning }]}>{c.enviado ? "✓" : "○"}</Text>
                      <Text style={[s.item, { flex: 1 }]}>{c.documento}{c.enviado ? "" : " · falta enviar"}</Text>
                    </View>
                    {!c.enviado && c.tipos?.[0] ? <EnviarDoc kind={c.tipos[0]} caso={id} onSent={carregar} testID={`painel-anexar-${i + 1}`} /> : null}
                  </View>
                ))}
                {d.pedido.checklist.some((c) => !c.enviado) ? (
                  <Pressable style={[s.bt, { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.brandPrimary }]} onPress={() => router.push(id === "meu-caso" ? ("/documents" as never) : ({ pathname: "/escritorio" } as never))} testID="painel-enviar-docs">
                    <Text style={[s.btT, { color: colors.brandPrimary }]}>Enviar os que faltam</Text>
                  </Pressable>
                ) : null}
              </View>
              <Pressable style={s.bt} onPress={() => Linking.openURL("https://meu.inss.gov.br")} testID="painel-meu-inss" accessibilityRole="link"><Text style={s.btT}>Abrir o Meu INSS</Text></Pressable>
            </View>
          </>
        )}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: colors.surfaceSecondary },
  wrap: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: 960, alignSelf: "center" },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md },
  cardLinha: { flexGrow: 1, flexBasis: 280 },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  destaque: { borderColor: colors.success, borderWidth: 2 },
  cardT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  cardV: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  val: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  item: { fontSize: fontSize.sm, color: colors.onSurface, paddingVertical: 2 },
  lab: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  passo: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", paddingVertical: spacing.xs },
  num: { width: 28, height: 28, borderRadius: 14, textAlign: "center", lineHeight: 28, fontWeight: "800", color: colors.onBrandPrimary, backgroundColor: colors.brandPrimary, overflow: "hidden" },
  bt: { minHeight: 48, justifyContent: "center", alignItems: "center", borderRadius: radius.md, backgroundColor: colors.brandPrimary, marginTop: spacing.sm },
  btT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  check: { gap: spacing.xs, marginTop: spacing.sm, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  checkLin: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", minHeight: 28 },
  checkIc: { fontSize: fontSize.base, fontWeight: "800", width: 20 },
  dica: { fontSize: fontSize.sm, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" },
  erro: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
});
