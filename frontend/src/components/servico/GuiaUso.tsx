import { AppLinks, APP_DO_DOC } from "@/src/components/servico/AppLinks";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Guia = { titulo: string; passos: string[]; kind?: string };
const G: [RegExp, Guia][] = [
  [/judicial|acao-justica|peticao/, { titulo: "Como usar a petição", passos: [
    "Revise o texto com o advogado responsável, que assina e protocola.",
    "Complete os campos [A PREENCHER] (o valor da causa vem do cálculo de atrasados, se houver).",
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
  [/pericia/, { titulo: "Como usar o preparo da perícia", passos: [
    "Confira a data, a hora e o local da perícia (ficam no Calendário).",
    "Separe laudos, exames, receitas e atestados recentes, na ordem do mais novo ao mais antigo.",
    "Leia o roteiro de perguntas e treine as respostas com o cliente, sem exageros.",
    "No dia, leve documento com foto e chegue com 30 minutos de antecedência."] }],
  [/simulacao|planejamento|aposentadoria/, { titulo: "Como usar a simulação", passos: [
    "No Tempo de contribuição, envie o CNIS, a carteira de trabalho e o PPP: os períodos entram sozinhos.",
    "Confira o nascimento, o sexo e os períodos; abra “Escolha a regra” para ver o que falta em cada regra.",
    "Em Média e rendimentos, confira os salários e informe a data do pedido (DIB).",
    "Gere o relatório: no fim ele traz a Conclusão e Recomendações com o passo a passo."] }],
  [/bpc|loas/, { titulo: "Como usar a análise do BPC", passos: [
    "Cadastre todas as pessoas que moram na casa e a renda de cada uma.",
    "Envie o CadÚnico atualizado e os laudos (se for por deficiência).",
    "Confira se a renda por pessoa fica dentro do limite e o que pode ser descontado.",
    "Faça o pedido no Meu INSS com o CadÚnico em dia e guarde o protocolo."] }],
  [/pensao|obito/, { titulo: "Como usar a análise da pensão", passos: [
    "Envie a certidão de óbito e o CNIS de quem faleceu.",
    "Cadastre os dependentes com a data de nascimento e o tempo de união.",
    "Confira o valor e a duração da cota de cada dependente no relatório.",
    "Peça a pensão no Meu INSS em até 90 dias do óbito para receber desde a data do falecimento."] }],
  [/exigencia|mob/, { titulo: "Como responder a exigência", passos: [
    "Leia o que o INSS pediu e o prazo (em geral, 30 dias).",
    "Separe cada documento indicado no parecer.",
    "No Meu INSS, abra o pedido em Consultar pedidos e anexe os documentos em Cumprir exigência.",
    "Guarde o comprovante e acompanhe o andamento."] }],
  [/requerimento/, { titulo: "Como fazer o pedido", passos: [
    "Confira os dados do pedido e a lista de documentos indicada.",
    "Entre no Meu INSS com a conta gov.br e toque em Novo pedido.",
    "Escolha o benefício indicado, anexe os documentos em PDF e envie.",
    "Guarde o número do protocolo e acompanhe em Consultar pedidos; responda exigências em até 30 dias."] }],
  [/relatorio-caso|diagnostico/, { titulo: "Como usar o relatório", passos: [
    "Leia o painel e as regras: o que já foi cumprido e o que falta.",
    "Corrija as pendências apontadas (CNIS, PPP, vínculos) antes do pedido.",
    "Baixe o PDF e entregue ao cliente ou junte ao processo.",
    "Refaça o relatório quando entrar documento novo."] }],
  [/guia-contribuicao|restituicao/, { titulo: "Como usar o cálculo das contribuições", passos: [
    "Confira as competências e os valores calculados.",
    "Para pagar em atraso, emita a guia (GPS) com os valores indicados, com juros e multa.",
    "Para restituição, junte os comprovantes e faça o pedido na Receita Federal (PER/DCOMP) ou no Meu INSS.",
    "Guarde os comprovantes de pagamento junto ao caso."] }],
  [/pagamento-nao-recebido|isencao-ir/, { titulo: "Como usar a análise", passos: [
    "Confira o que foi encontrado e os documentos pedidos.",
    "Faça o pedido indicado no Meu INSS (ou na fonte pagadora, para isenção do IR), com o laudo ou os extratos.",
    "Guarde o protocolo e acompanhe o prazo de resposta.",
    "Se negar, use o recurso ou a petição do app."] }],
  [/correcao-vinculos|analise-documental|auditoria|mapa-/, { titulo: "Como usar a conferência dos documentos", passos: [
    "Veja cada vínculo ou documento com pendência e o motivo.",
    "Separe a prova indicada (CTPS, holerite, PPP, LTCAT).",
    "Peça a correção no Meu INSS (Acerto de vínculos) ou à empresa, conforme o caso.",
    "Depois de corrigido, envie o CNIS novo para atualizar o tempo."] }],
  [/peca-administrativa/, { titulo: "Como usar a peça administrativa", passos: [
    "Revise o texto e complete os campos [A PREENCHER].",
    "Baixe o PDF e protocole no Meu INSS (ou no órgão indicado), com os documentos citados.",
    "Guarde o protocolo e acompanhe o prazo."] }],
  [/acompanhamento/, { titulo: "Como acompanhar o caso", passos: [
    "Veja a etapa atual e o próximo prazo.",
    "Avise o cliente pelos botões de mensagem quando houver novidade.",
    "Registre cada protocolo e decisão para manter a linha do tempo em dia."] }],
  [/folha|pdv|nota|fiscal|nfse|nfe|das|gps/, { titulo: "Como usar o serviço", passos: [
    "Confira os dados da empresa e do período antes de começar.",
    "Preencha ou importe as informações pedidas em cada etapa (a lâmpada explica cada campo).",
    "Revise o resumo e confirme a emissão ou o envio.",
    "Baixe o comprovante e guarde junto com os documentos do mês."] }],
];
const PADRAO: Guia = { titulo: "Como usar o resultado", passos: [
  "Leia o resultado com calma e confira os seus dados.",
  "Veja o que já está comprovado e o que ainda falta comprovar.",
  "Envie nesta mesma tela o que estiver faltando para deixar o resultado mais completo.",
  "Baixe o PDF e guarde: ele registra a data e os documentos usados.",
  "Se tiver dúvida, fale com o suporte pelo app."] };

const DOCS: Guia[] = [
  { kind: "cnis", titulo: "Como obter o CNIS com remunerações", passos: [
    "Abra o Meu INSS (site meu.inss.gov.br ou aplicativo) e entre com a sua conta gov.br.",
    "Na tela inicial, toque em Extrato de contribuição (CNIS) e escolha o extrato COM REMUNERAÇÕES (Relações Previdenciárias e Remunerações). O extrato simples não serve: sem os salários não dá para calcular.",
    "Escolha Baixar PDF e salve o arquivo no celular ou no computador.",
    "Envie o PDF aqui mesmo, no espaço do CNIS desta tela."] },
  { kind: "ppp", titulo: "Como obter o PPP", passos: [
    "O que é: o PPP é um formulário que a empresa preenche contando os riscos do seu trabalho (barulho, produtos químicos, eletricidade, hospital). Com ele, esse tempo pode contar a mais para a aposentadoria.",
    "Pelo celular (empregos de 2023 em diante): no app Meu INSS, procure 'PPP' e baixe o PDF que a empresa enviou.",
    "Empregos mais antigos: peça o PPP por escrito ao RH da empresa. Ela é obrigada a entregar, assinado e com o carimbo e o CNPJ.",
    "Se a empresa fechou, peça ajuda ao sindicato da sua profissão.",
    "Envie aqui mesmo, no espaço do PPP desta tela, o arquivo ou a foto legível de todas as páginas."] },
  { kind: "dtc", titulo: "Trabalhou em prefeitura ou órgão público? DTC e DTS", passos: [
    "Se você era contratado, comissionado ou temporário e descontava INSS, peça ao RH do órgão a DTC (Declaração de Tempo de Contribuição) e a DTS (Declaração de Tempo de Serviço).",
    "A DTC confirma o tempo de contribuição ao INSS; a DTS mostra o cargo, as datas e as faltas ou licenças. Muitas vezes esse tempo não aparece certo no extrato do INSS.",
    "Leve RG, CPF e o número do PIS/PASEP. Peça a DTC no modelo do INSS (Anexo IV da IN PRES/INSS 128/2022), assinada pelo responsável.",
    "Envie aqui e, depois, anexe no Meu INSS junto do pedido."] },
  { kind: "ctc", titulo: "Foi servidor concursado? CTC", passos: [
    "Se foi servidor efetivo com previdência própria (regime próprio), esse tempo só vai para o INSS com a CTC (Certidão de Tempo de Contribuição).",
    "Peça no instituto de previdência ou no RH do órgão. Dá para trazer só uma parte do tempo, só o que falta para completar a regra.",
    "Atenção: o tempo trazido sai do regime próprio e muda a contagem para se aposentar como servidor; o mesmo período não conta nos dois lugares.",
    "Envie a CTC aqui e, depois, no Meu INSS, em 'Averbação de tempo de contribuição' ou no pedido de aposentadoria."] },
];

/** Passo a passo de como obter o CNIS e o PPP, lembrado em todos os serviços e na tela de documentos. */
export function GuiaDocs({ testID = "guia-docs", enviados = [], so }: { testID?: string; enviados?: string[]; so?: string[] }) {
  const [aberto, setAberto] = useState<number | null>(null);
  const falta = DOCS.map((g, k) => ({ g, k, kind: g.kind as string })).filter(({ kind }) => !enviados.includes(kind) && (so ? so.includes(kind) : kind === "cnis" || kind === "ppp"));  // só o que o serviço pede e ainda não foi enviado
  if (!falta.length) return null;
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>Documentos: como obter</Text>
      {falta.map(({ g, k }) => (
        <View key={g.titulo} style={{ gap: spacing.xs }}>
          <Pressable onPress={() => setAberto(aberto === k ? null : k)} style={s.head} accessibilityRole="button" testID={`${testID}-${g.kind}`}>
            <MaterialCommunityIcons name="file-document-outline" size={22} color={colors.brandPrimary} />
            <Text style={[s.p, { fontWeight: "700" }]}>{g.titulo}</Text>
            <MaterialCommunityIcons name={aberto === k ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
          </Pressable>
          {aberto === k ? g.passos.map((p, i) => (
            <View key={i} style={s.row}><View style={s.num}><Text style={s.numT}>{i + 1}</Text></View><Text style={s.p}>{p}</Text></View>
          )) : null}
          {aberto === k ? <AppLinks apps={APP_DO_DOC[g.kind || ""] || []} testID={`${testID}-${g.kind}-apps`} /> : null}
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
