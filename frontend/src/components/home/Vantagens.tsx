import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

// Chamadas comerciais por perfil: a vantagem do Aposentei! e o ganho de tempo e de tranquilidade para quem usa
export const VANTAGENS: Record<string, { titulo: string; itens: [string, string, string][]; nao: string }> = {
  consumidor: { titulo: "O seu tempo de contribuição pode valer mais", nao: "O app não faz o pedido por você no INSS nem substitui o advogado: você decide e protocola com o material pronto.", itens: [
    ["calendar-arrow-left", "Aposentar antes e receber mais", "Corrigir o cadastro antecipa a aposentadoria e aumenta o valor do benefício."],
    ["file-search-outline", "Confere o documento, não só o número", "Diferente da calculadora do Meu INSS: mostra o que falta comprovar, com a página e o trecho de origem."],
    ["file-document-edit-outline", "Pedido e recurso prontos", "Todos na assinatura, a partir de R$ 49,90 por mês: cada serviço com IA gasta 1 crédito."]] },
  escritorio: { titulo: "O caso se decide no documento, não no cálculo", nao: "Não protocola no INSS nem na Justiça e não substitui a sua análise jurídica.", itens: [
    ["file-find-outline", "CNIS e PPP lidos linha por linha", "Vínculos, salários, tempo especial e pendências conferidos, com o resultado da análise pronto."],
    ["format-quote-close", "Cada ponto com página e trecho", "Onde está o que sustenta ou derruba cada período, pronto para a peça."],
    ["gavel", "Da conferência à minuta", "Você revisa e assina; todos os serviços na assinatura, limitados pelos créditos."]] },
  contabil: { titulo: "A sua folha já tem a prova. Falta transformar em documento", nao: "Não transmite ao eSocial nem substitui o seu sistema de folha.", itens: [
    ["database-check-outline", "Você já tem os dados", "Folha, eSocial, GFIP e o que alimenta o PPP estão com você."],
    ["clipboard-search-outline", "Empresa de conferência", "Não é outro sistema de folha: é auditoria, com preço por auditoria."],
    ["chart-timeline-variant", "Duas frentes", "Passivo por competência e tempo especial por função."]] },
  empresa: { titulo: "O passivo previdenciário não aparece no balanço", nao: "Não transmite ao eSocial e não substitui o LTCAT nem a defesa feita por advogado.", itens: [
    ["history", "Onde ele nasce", "Competências antigas, PPP assinado sem conferência e exposição não declarada."],
    ["radar", "Veja antes da fiscalização", "Auditoria de exposição e de passivo, com o risco em valores."],
    ["shield-check-outline", "Defesa do auto de infração", "Mapa do auto, tese e orientação da defesa a partir dos documentos."]] },
};

export function Vantagens({ perfil }: { perfil: string }) {
  const v = VANTAGENS[perfil] || VANTAGENS.consumidor;
  return (
    <View style={st.box} testID="home-vantagens">
      <Text style={st.h}>{v.titulo}</Text>
      <View style={st.grid}>
        {v.itens.map(([ic, t, d]) => (
          <View key={t} style={st.item}>
            <MaterialCommunityIcons name={ic as any} size={26} color={colors.brandPrimary} />
            <View style={{ flex: 1 }}><Text style={st.t}>{t}</Text><Text style={st.d}>{d}</Text></View>
          </View>
        ))}
      </View>
      <Text style={st.nao} testID="home-vantagens-nao">Tudo parte do documento e cita a página e o trecho de origem. {v.nao}</Text>
    </View>
  );
}

const st = StyleSheet.create({
  nao: { fontSize: 13, color: colors.muted, lineHeight: 18 },
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md },
  item: { flexDirection: "row", gap: spacing.sm, flexGrow: 1, flexBasis: 260 },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
});
