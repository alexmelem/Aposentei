import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Guia = { titulo: string; passos: string[] };
const G: [RegExp, Guia][] = [
  [/judicial|acao-justica|peticao/, { titulo: "Como usar a petição", passos: [
    "Revise o texto com o advogado responsável, que assina e protocola.",
    "Complete o valor da causa e os campos [A PREENCHER].",
    "Junte os documentos citados na seção de provas, na ordem indicada.",
    "O protocolo é feito pelo advogado no sistema do tribunal."] }],
  [/recurso/, { titulo: "Como usar o seu recurso", passos: [
    "Leia o recurso inteiro e confira cada dado: nome, CPF, número do benefício e datas.",
    "Se faltar algo marcado como [A PREENCHER], complete antes de enviar.",
    "Baixe o arquivo em PDF.",
    "Entre no Meu INSS (site ou aplicativo) com a sua conta gov.br.",
    "Toque em Novo pedido, procure Recurso e escolha o recurso do seu benefício.",
    "Anexe o PDF do recurso e os documentos que comprovam o que você disse.",
    "Envie e guarde o número do protocolo. Acompanhe em Consultar pedidos.",
    "O prazo é de 30 dias contados da data em que você soube da decisão. Não deixe para o último dia."] }],
  [/revisao/, { titulo: "Como usar a análise de revisão", passos: [
    "Leia o que foi encontrado e o que ainda falta comprovar.",
    "Separe os documentos indicados para cada ponto.",
    "Se quiser pedir a revisão, use o serviço de petição ou leve o resultado a um advogado.",
    "Guarde o PDF: ele registra a data e os documentos usados."] }],
  [/defesa|auto|tese-defensiva/, { titulo: "Como usar o guia de defesa", passos: [
    "Confira os dados do auto de infração e a data em que a empresa foi notificada.",
    "Reúna os documentos indicados na seção de prova documental.",
    "Entregue o guia ao profissional habilitado, que redige e protocola a defesa no prazo do órgão.",
    "Guarde o protocolo de entrega."] }],
  [/cnis|ppp|conferencia|tempo|carencia/, { titulo: "Como usar a conferência", passos: [
    "Veja o que está comprovado, o que está divergente e o que está ausente.",
    "Para cada divergência, separe o documento que corrige (carteira, contracheque, PPP).",
    "Peça a correção do CNIS no Meu INSS, em Novo pedido > Atualizar CNIS, anexando os documentos.",
    "Depois da correção, faça uma nova conferência para ver o resultado atualizado."] }],
];
const PADRAO: Guia = { titulo: "Como usar o resultado", passos: [
  "Leia o resultado com calma e confira os seus dados.",
  "Veja o que já está comprovado e o que ainda falta comprovar.",
  "Envie nesta mesma tela o que estiver faltando para deixar o resultado mais completo.",
  "Baixe o PDF e guarde: ele registra a data e os documentos usados.",
  "Se tiver dúvida, fale com o suporte pelo app."] };

const DOCS: Guia[] = [
  { titulo: "Como obter o CNIS", passos: [
    "Abra o Meu INSS (site meu.inss.gov.br ou aplicativo) e entre com a sua conta gov.br.",
    "Na tela inicial, toque em Extrato de contribuição (CNIS).",
    "Escolha Baixar PDF e salve o arquivo no celular ou no computador.",
    "Envie o PDF aqui mesmo, no espaço do CNIS desta tela."] },
  { titulo: "Como obter o PPP", passos: [
    "O que é: o PPP é um formulário que a empresa preenche contando os riscos do seu trabalho (barulho, produtos químicos, eletricidade, hospital). Com ele, esse tempo pode contar a mais para a aposentadoria.",
    "Pelo celular (empregos de 2023 em diante): no app Meu INSS, procure 'PPP' e baixe o PDF que a empresa enviou.",
    "Empregos mais antigos: peça o PPP por escrito ao RH da empresa. Ela é obrigada a entregar, assinado e com o carimbo e o CNPJ.",
    "Se a empresa fechou, peça ajuda ao sindicato da sua profissão.",
    "Envie aqui mesmo, no espaço do PPP desta tela, o arquivo ou a foto legível de todas as páginas."] },
];

/** Passo a passo de como obter o CNIS e o PPP, lembrado em todos os serviços e na tela de documentos. */
export function GuiaDocs({ testID = "guia-docs", enviados = [], so }: { testID?: string; enviados?: string[]; so?: string[] }) {
  const [aberto, setAberto] = useState<number | null>(null);
  const falta = DOCS.map((g, k) => ({ g, k, kind: k === 0 ? "cnis" : "ppp" })).filter(({ kind }) => !enviados.includes(kind) && (!so || so.includes(kind)));  // só o que o serviço pede e ainda não foi enviado
  if (!falta.length) return null;
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>Documentos: como obter</Text>
      {falta.map(({ g, k }) => (
        <View key={g.titulo} style={{ gap: spacing.xs }}>
          <Pressable onPress={() => setAberto(aberto === k ? null : k)} style={s.head} accessibilityRole="button" testID={`${testID}-${k === 0 ? "cnis" : "ppp"}`}>
            <MaterialCommunityIcons name="file-document-outline" size={22} color={colors.brandPrimary} />
            <Text style={[s.p, { fontWeight: "700" }]}>{g.titulo}</Text>
            <MaterialCommunityIcons name={aberto === k ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
          </Pressable>
          {aberto === k ? g.passos.map((p, i) => (
            <View key={i} style={s.row}><View style={s.num}><Text style={s.numT}>{i + 1}</Text></View><Text style={s.p}>{p}</Text></View>
          )) : null}
        </View>
      ))}
    </View>
  );
}

/** Guia passo a passo, em todos os serviços, de como usar o resultado. */
export function GuiaUso({ slug, testID = "guia-uso" }: { slug: string; testID?: string }) {
  const g = G.find(([rx]) => rx.test(slug))?.[1] || PADRAO;
  const [aberto, setAberto] = useState(true);
  return (
    <View style={s.card} testID={testID}>
      <Pressable onPress={() => setAberto(!aberto)} style={s.head} accessibilityRole="button" testID={`${testID}-toggle`}>
        <MaterialCommunityIcons name="map-marker-path" size={24} color={colors.brandPrimary} />
        <Text style={s.h}>{g.titulo}</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {aberto ? g.passos.map((p, i) => (
        <View key={i} style={s.row} testID={`${testID}-passo-${i + 1}`}>
          <View style={s.num}><Text style={s.numT}>{i + 1}</Text></View>
          <Text style={s.p}>{p}</Text>
        </View>
      )) : null}
    </View>
  );
}


const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, marginTop: spacing.md },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  h: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  num: { width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  numT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary },
  p: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
});
