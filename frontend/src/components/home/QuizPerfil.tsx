import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Pergunta com opções; cada opção leva a outra pergunta ou ao serviço indicado (no máximo 4 perguntas). */
type No = { p: string; o: [string, No | string][] };

const ARVORE: Record<string, No> = {
  consumidor: { p: "Você já recebe algum benefício do INSS?", o: [
    ["Sim, já recebo", { p: "O que te preocupa no benefício?", o: [
      ["O valor parece baixo", "revisao-beneficio"],
      ["Um pagamento não caiu", "pagamento-nao-recebido"],
      ["Tenho doença grave e pago IR", "isencao-ir-doenca-grave"]] }],
    ["Fiz um pedido e estou esperando", { p: "Como está o seu pedido?", o: [
      ["Foi negado", "recurso-negativa"],
      ["Tenho perícia marcada", "preparacao-pericia"],
      ["Ainda em análise", "acompanhamento-caso"]] }],
    ["Ainda não", { p: "O que você quer descobrir?", o: [
      ["Se eu tenho direito a algum benefício", "diagnostico-caso"],
      ["Quando e com quanto vou me aposentar", "simulacao-beneficio"],
      ["Se o meu CNIS está certo", { p: "Você trabalhou exposto a ruído, calor, produtos químicos ou risco?", o: [
        ["Sim", "relatorio-caso-especial"], ["Não", "relatorio-caso"]] }],
      ["Contribuições e imposto", { p: "Qual é a sua situação?", o: [
        ["Tenho contribuições atrasadas", "guia-contribuicao-atraso"],
        ["Pago INSS em mais de um emprego", "restituicao-teto"],
        ["Sou sócio de empresa", "planejamento-empresario"]] }]] }]] },
  escritorio: { p: "Em que fase está o caso do cliente?", o: [
    ["Primeiro atendimento", "diagnostico-caso"],
    ["Conferir os documentos", { p: "O cliente tem tempo especial?", o: [
      ["Sim", "leitura-cnis-ppp"],
      ["Não", { p: "Falta vínculo ou salário no CNIS?", o: [["Sim", "correcao-vinculos"], ["Não ou não sei", "leitura-cnis"]] }]] }],
    ["Planejar a aposentadoria", "simulacao-aposentadoria"],
    ["Pedido negado", { p: "Onde você quer atuar?", o: [["No INSS (recurso)", "recurso-indeferimento"], ["Na Justiça", "acao-justica"]] }],
    ["Benefício já concedido", { p: "O que precisa ser conferido?", o: [["Se o valor está certo", "analise-revisao"], ["Pagamentos atrasados ou a menor", "conferencia-pagamento"]] }]] },
  contabil: { p: "O que mais toma o seu tempo hoje?", o: [
    ["A folha do mês", "folha-pagamento"],
    ["Conferências", { p: "O que você precisa conferir?", o: [
      ["eSocial com a folha", "conferencia-evento-folha"], ["Retenção de 11%", "conferencia-retencao"], ["Compensação previdenciária", "conferencia-compensacao"]] }],
    ["Auto de infração", { p: "Em que ponto está a defesa?", o: [
      ["Entender o auto", "mapa-auto-infracao"], ["Escolher a tese", "tese-defensiva-auto"], ["Defesa pronta para protocolar", "guia-defesa-administrativa"]] }],
    ["Custo e risco do cliente", { p: "O que o cliente quer saber?", o: [
      ["Qual regime custa menos", "simulacao-desoneracao"], ["Quanto há de passivo", "diagnostico-passivo"], ["Quem vai se aposentar", "mapa-envelhecimento"]] }]] },
  empresa: { p: "Qual é a prioridade agora?", o: [
    ["Folha de pagamento", "folha-pagamento"],
    ["Fiscalização", { p: "A empresa já recebeu auto de infração?", o: [
      ["Sim", { p: "Do que você precisa?", o: [["Entender o auto", "mapa-auto-infracao"], ["Defesa pronta", "guia-orientacao-defesa"]] }],
      ["Não, quero prevenir", "auditoria-exposicao"]] }],
    ["Risco e passivo", "diagnostico-passivo"],
    ["Aposentadorias da equipe", "mapa-envelhecimento"],
    ["Conferir o eSocial", "conferencia-evento-folha"]] },
};
const PERFIL: Record<string, string> = { anterior: "consumidor", membro: "escritorio" };

/** Mini questionário no início do perfil: até 4 perguntas e, no fim, o serviço principal indicado. */
export function QuizPerfil({ perfil: p0, testID = "quiz-perfil", noEspaco = false }: { perfil: string; testID?: string; noEspaco?: boolean }) {
  const router = useRouter();
  const perfil = ARVORE[PERFIL[p0] || p0] ? PERFIL[p0] || p0 : "consumidor";
  const chave = `quiz_perfil_${perfil}`;
  const [trilha, setTrilha] = useState<No[]>([ARVORE[perfil]]);
  const [fim, setFim] = useState<string | null>(null);
  const [itens, setItens] = useState<Record<string, any>>({});
  useEffect(() => {
    setTrilha([ARVORE[perfil]]); setFim(null);
    AsyncStorage.getItem(chave).then((v) => { if (v) setFim(v); }).catch(() => {});
    api<any>(`/catalogo?perfil=${perfil}`).then((r) => setItens(Object.fromEntries((r.itens || []).map((i: any) => [i.slug, i])))).catch(() => {});
  }, [perfil, chave]);
  const no = trilha[trilha.length - 1];
  const escolher = (alvo: No | string) => {
    if (typeof alvo === "string") { setFim(alvo); AsyncStorage.setItem(chave, alvo).catch(() => {}); } else setTrilha([...trilha, alvo]);
  };
  const refazer = () => { setTrilha([ARVORE[perfil]]); setFim(null); AsyncStorage.removeItem(chave).catch(() => {}); };
  const abrir = (slug: string) => router.push((noEspaco ? { pathname: "/espaco-servico/[slug]", params: { slug } } : perfil === "consumidor" ? { pathname: "/servico/[slug]", params: { slug } } : { pathname: "/previa/[slug]", params: { slug, perfil } }) as any);
  const it = fim ? itens[fim] : null;
  const preco = it ? (it.modelo === "assinatura" ? it.preco_mensal_centavos : it.preco_centavos) : null;
  return (
    <View style={s.card} testID={testID}>
      {fim ? (<>
        <View style={s.head}><MaterialCommunityIcons name="star-circle" size={24} color={colors.brandPrimary} /><Text style={s.tag}>O serviço principal para você</Text></View>
        <Text style={s.h} testID={`${testID}-resultado`}>{it?.nome || "Carregando…"}</Text>
        {it?.resultado || it?.descricao ? <Text style={s.p} numberOfLines={3}>{it.resultado || it.descricao}</Text> : null}
        {perfil === "consumidor" && preco ? <Text style={s.preco}>{it.modelo === "assinatura" ? `R$ ${(preco / 100).toFixed(2).replace(".", ",").replace(",00", "")}/mês` : it.creditos_ia === 0 ? "Na assinatura · sem crédito" : "Na assinatura · 1 crédito de IA"}</Text> : perfil === "consumidor" && it ? <Text style={s.preco}>Gratuito</Text> : null}
        <Pressable testID={`${testID}-abrir`} onPress={() => abrir(fim)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Ver o serviço</Text></Pressable>
        <Pressable testID={`${testID}-refazer`} onPress={refazer} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Refazer as perguntas</Text></Pressable>
      </>) : (<>
        <View style={s.head}>
          <MaterialCommunityIcons name="help-circle-outline" size={24} color={colors.brandPrimary} />
          <Text style={s.tag}>Qual serviço você precisa? · pergunta {trilha.length}</Text>
        </View>
        <Text style={s.h} testID={`${testID}-pergunta`}>{no.p}</Text>
        {no.o.map(([t, alvo], i) => (
          <Pressable key={t} testID={`${testID}-op-${i}`} onPress={() => escolher(alvo)} style={({ pressed }) => [s.op, pressed && { borderColor: colors.brandPrimary }]} accessibilityRole="button">
            <Text style={s.opT}>{t}</Text>
            <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
          </Pressable>
        ))}
        {trilha.length > 1 ? <Pressable testID={`${testID}-voltar`} onPress={() => setTrilha(trilha.slice(0, -1))} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Voltar</Text></Pressable> : null}
      </>)}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface, marginBottom: spacing.md },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  tag: { flex: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.base, color: colors.muted, lineHeight: 22 },
  preco: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  op: { flexDirection: "row", alignItems: "center", minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  opT: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.base },
  link: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.sm, textDecorationLine: "underline" },
});
