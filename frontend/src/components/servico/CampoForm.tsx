import { useEffect, useRef, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PainelAjuda, ajudaDe } from "@/src/components/servico/AjudaEscolha";

export type Campo = { id: string; rotulo: string; tipo: string; opcoes?: { v: string; r: string }[]; ajuda?: string };

const TECLADO: Record<string, any> = { numero: "numeric", moeda: "decimal-pad", data: "numbers-and-punctuation", competencia: "numbers-and-punctuation" };
const MASCARA: Record<string, string> = { data: "dd/mm/aaaa", competencia: "MM/AAAA", moeda: "0,00" };

// dica em linguagem simples, mostrada no balão quando a pessoa toca no campo
const DICAS: Record<string, string> = {
  empresa: "Nome da empresa como está na carteira de trabalho ou no extrato do INSS (CNIS).",
  inicio: "Dia em que começou nesse trabalho. Está na página do contrato da carteira ou no CNIS.",
  fim: "Dia em que saiu. Se ainda trabalha lá, deixe em branco.",
  funcao: "O cargo escrito na carteira (ex.: auxiliar de produção, enfermeira, motorista).",
  especial: "Marque Sim se trabalhou com barulho alto, produtos químicos, eletricidade, hospital ou outro risco à saúde. Esse tempo pode valer mais.",
  no_cnis: "Abra o extrato do Meu INSS (CNIS). Se esse trabalho não aparece lá, marque Não: o app mostra como incluir.",
  ppp: "É um formulário que a empresa entrega mostrando os riscos do trabalho. Se não tem, o app explica como pedir.",
  sexo: "As regras de idade e tempo do INSS são diferentes para homens e mulheres.",
  nascimento: "Sua data de nascimento, como está no documento de identidade.",
  tempo_anos: "Some todo o tempo em que pagou INSS. Está no extrato do Meu INSS (CNIS). Não sabe? Envie o CNIS que o app calcula.",
  tempo_meses: "Os meses que sobram além dos anos completos (de 1 a 12).",
  tempo_2019_anos: "Tempo que você tinha em 13/11/2019. Se não souber, deixe em branco que o app estima.",
  media_atual: "A média dos seus salários de contribuição. Aparece no extrato do Meu INSS. Pode deixar em branco.",
  valor_desejado: "Quanto gostaria de receber por mês de aposentadoria.",
  orcamento: "O valor máximo que você pode pagar de INSS por mês. Pode deixar em branco.",
  contribuicao_atual: "Valor sobre o qual você paga INSS hoje (pró-labore ou salário).",
  idade_pretendida: "Com quantos anos gostaria de parar. Em branco, o app mostra a data mais cedo possível.",
  cliente: "Nome que vai aparecer no relatório.",
  competencia: "Mês e ano no formato MM/AAAA (ex.: 03/2024).",
  remuneracao: "Valor bruto do salário ou pró-labore do mês.",
  nb: "Número do benefício: está na carta de concessão ou no Meu INSS (10 números).",
  der: "Dia em que você fez o pedido no INSS. Está na carta ou no protocolo.",
  dib: "Dia em que o benefício começou a valer. Está na carta de concessão.",
  rmi: "O primeiro valor do benefício, escrito na carta de concessão.",
  nit: "Número do PIS/NIT. Está na carteira de trabalho ou no Meu INSS.",
  cnpj: "Os 14 números do CNPJ da empresa.",
  data_pagamento: "Dia em que pretende pagar a guia. Multa e juros são calculados até essa data.",
  doenca: "Nome da doença como está no laudo médico.",
  data_laudo: "Data do primeiro laudo que mostra a doença.",
  rendimento: "Total da aposentadoria tributável no ano. Está no informe de rendimentos do INSS.",
  ir_retido: "Imposto de renda descontado no ano. Também está no informe de rendimentos.",
  objetivo: "Escolha o que é mais importante para você: aposentar mais cedo, pagar menos ou receber um valor maior.",
  forma: "Como você paga o INSS hoje: como empregado, pró-labore, autônomo (carnê) ou não paga.",
  simples: "Se a empresa paga os impostos numa guia única (DAS), ela está no Simples Nacional. Pergunte ao contador se não souber.",
  periodicidade_pag: "Escolha de quanto em quanto tempo prefere pagar a contribuição.",
  categoria_reduzida: "Professor(a) de ensino básico e trabalhador rural podem se aposentar com menos tempo.",
  orgao_publico: "Conta trabalho em prefeitura, estado ou outro órgão público, mesmo como contratado.",
  socio_sem_inss: "Marque Sim se já teve empresa (como sócio) em algum período sem pagar INSS.",
  pcd: "Se tem deficiência, a aposentadoria pode sair mais cedo. O INSS confirma em avaliação.",
  tempo_especial_anos: "Tempo trabalhado exposto a risco à saúde (ruído, calor, químicos, hospital, eletricidade). Comprova com o PPP de cada empresa; até 28/04/1995 também vale a função anotada na carteira (ex.: soldador, motorista de caminhão, enfermeira). Some só esses períodos.",
  tempo_magisterio_anos: "Some só o tempo como professor(a) de educação infantil, fundamental ou médio (sala de aula, direção, coordenação ou orientação na escola). Comprova com declaração da escola ou CTPS. Faculdade não conta.",
  tempo_rural_anos: "Tempo trabalhando na roça, pesca ou extrativismo com a família, sem empregados (segurado especial). Comprova com autodeclaração e documentos do período: bloco de produtor, contrato de arrendamento, certidão com profissão de lavrador, ITR, sindicato rural.",
  tempo_1998_anos: "Tempo de contribuição até 16/12/1998 (data da EC 20). Serve para ver a aposentadoria proporcional. Está no CNIS: some os vínculos até essa data. Pode deixar em branco.",
  tempo_pcd_anos: "Tempo que você trabalhou ou contribuiu já tendo a deficiência. Some só os períodos depois que a deficiência começou (está no laudo).",
  grau_especial: "Escolha pelo tipo de risco que aparece no PPP (campo do agente nocivo).",
  grau_deficiencia: "Escolha o que mais parece com o seu dia a dia. O grau final é definido pela perícia do INSS.",
  beneficio: "Escolha o benefício que você quer pedir.",
  base_folha: "Total da base de INSS da folha naquela competência. Está no resumo da folha (relatório de encargos).",
  base_esocial: "Base de INSS que foi enviada ao eSocial na mesma competência. Veja no totalizador S-5011 ou na DCTFWeb.",
  inss_folha: "INSS calculado na folha (parte da empresa e dos empregados) naquela competência.",
  inss_declarado: "INSS que saiu na DCTFWeb/DARF da competência. Diferença para a folha indica erro de envio.",
  trabalhador: "Nome ou matrícula da pessoa, como está na folha ou no holerite.",
  descontado: "Soma do INSS descontado no mês. Está no holerite ou no informe de rendimentos.",
  outros_vinculos: "Se a pessoa tem outro emprego no mesmo mês, informe o salário de lá. Ajuda a ver se passou do teto.",
  receita_bruta: "Faturamento bruto do mês, sem descontar impostos. Está no livro de saídas ou no DAS/apuração.",
  aliquota_cprb: "Percentual da Contribuição sobre a Receita Bruta da sua atividade (Lei 12.546/2011). Ex.: 4,5.",
  valor_indevido: "Quanto foi pago a mais ou sem ser devido, conforme a apuração ou a decisão.",
  compensado: "Quanto desse valor já foi usado em compensação (PER/DCOMP ou DCTFWeb). Deixe 0 se ainda não usou.",
  trabalhadores: "Quantas pessoas trabalham nessa situação. Use a quantidade do último eSocial ou da folha.",
  salario_medio: "Média dos salários dessas pessoas, sem horas extras eventuais.",
  anos_especial: "Por quanto tempo a pessoa ficou exposta ao agente nocivo. Veja nas datas do PPP.",
  recolhe_adicional: "Adicional do GILRAT para aposentadoria especial (6%, 9% ou 12%). Aparece no código de exposição da GFIP/eSocial.",
  ltcat_atualizado: "O laudo técnico (LTCAT) foi refeito depois da última mudança no ambiente ou nos últimos anos?",
  setor: "Setor ou função onde a pessoa trabalha, como está no PPP ou no LTCAT.",
  agente: "Risco que aparece no PPP: ruído, calor, poeira, produto químico ou outro.",
  medicao: "Valor medido do agente, como está no LTCAT (ex.: 88 para ruído em dB).",
  codigo_gfip: "Código de exposição a agente nocivo informado na GFIP/eSocial (ex.: 04 para 25 anos).",
  epi_eficaz: "No PPP, campo EPI eficaz (S/N). Para ruído, o EPI não afasta o tempo especial (STF, Tema 555).",
  ltcat_ano: "Ano em que o laudo técnico (LTCAT) foi assinado.",
  contribuinte: "Razão social da empresa como está no auto de infração.",
  data_ciencia: "Dia em que a empresa recebeu ou foi notificada do auto. O prazo de defesa (30 dias) conta a partir dela.",
  valor_principal: "Valor do tributo cobrado no auto, sem multa e juros.",
  multa: "Valor da multa que está no auto. Se vier em branco, o app calcula pela data.",
  juros: "Juros cobrados no auto (Selic). Se vier em branco, o app calcula pela data.",
  tipo_multa: "Multa de mora (atraso) ou de ofício (lançada pelo fiscal, em geral 75%). Está no demonstrativo do auto.",
  competencia_inicial: "Primeiro mês e ano que o auto cobra. Competências com mais de 5 anos podem estar prescritas.",
  competencia_final: "Último mês e ano cobrado no auto.",
  houve_pagamento: "Se a empresa pagou parte no período, o prazo de decadência é contado de outro jeito (CTN, art. 150).",
  erros: "Escreva cada erro que achou no auto, um por linha: valor errado, competência repetida, base de cálculo indevida.",
  especie: "Tipo do benefício que está na carta de concessão (ex.: aposentadoria por idade, B41).",
  salario_beneficio: "Valor do salário de benefício que está na carta de concessão, antes do coeficiente.",
  media_calculada: "Se você já fez a conta da média, informe para comparar. Não sabe? Deixe em branco.",
  media_80: "Média dos 80% maiores salários desde 07/1994. Só para benefícios antigos; deixe em branco se não souber.",
  bruto: "Valor antes dos descontos, como aparece no extrato de pagamento (HISCRE) do Meu INSS.",
  liquido: "Valor que caiu na conta, depois dos descontos.",
  titular: "Nome completo do titular do benefício, como está no documento.",
  pessoas: "Conte todos que moram na casa e dividem as despesas, incluindo você.",
  renda_familia: "Some a renda de todos da casa no mês. Benefícios de outro idoso ou PCD de até 1 salário mínimo não entram.",
  cadunico: "O CadÚnico precisa estar atualizado nos últimos 2 anos. Consulte no app Meu CadÚnico ou no CRAS.",
  sequela: "Sequela é a limitação que ficou depois do acidente e reduz a sua capacidade para o trabalho de antes.",
  data_cessacao: "Data em que parou de receber o auxílio por incapacidade. Está no extrato do Meu INSS.",
  nome_fonte: "Quem paga a aposentadoria ou pensão. Deixe vazio se for o INSS.",
  cnpj_fonte: "CNPJ de quem paga (fundo de pensão, órgão público). Deixe vazio se for o INSS.",
  tem_65: "Quem tem 65 anos ou mais tem parcela isenta extra no IR da aposentadoria.",
  situacao_receita: "Se a declaração está normal, em malha ou com exigência na Receita. Veja no e-CAC.",
  prazo_exigencia: "Data limite que a Receita deu para responder, se houver intimação.",
  decimo_terceiro: "Valor bruto do 13º do ano. Está no informe de rendimentos.",
  ir_13: "Imposto retido no 13º, no informe de rendimentos (tributação exclusiva).",
  vinculo: "Nome da empresa onde o desconto foi feito.",
  aliquota: "Contribuinte individual: 20% (plano normal) ou 11% (plano simplificado, sem tempo de contribuição para aposentadoria por tempo).",
  media_indenizacao: "Para meses com mais de 5 anos, o INSS calcula pela média dos seus salários. Veja no CNIS.",
  salario: "Valor sobre o qual vai pagar os 20%. Entre o salário mínimo e o teto do INSS.",
  pcd_cuidados: "Grau de ajuda que precisa para se cuidar no dia a dia. Usado só quando o laudo não diz o grau.",
  pcd_locomocao: "Grau de dificuldade para sair de casa, usar transporte e se deslocar.",
  pcd_trabalho: "Grau de dificuldade para trabalhar e se comunicar.",
  pcd_laudo: "Data do primeiro laudo médico que fala da deficiência.",
  reduzida_anos: "Anos de professor(a) em sala de aula ou de trabalho rural, que têm regra própria.",
  socio_remunerado: "Sócio que recebia pró-labore deveria contribuir. Sem pró-labore, o tempo só conta se pagar como contribuinte individual.",
  socio_anos: "Anos como sócio sem contribuição ao INSS. Podem ser pagos em atraso (indenização).",
  rpps_trazer: "Tempo de servidor público pode ser levado ao INSS com a CTC do órgão (contagem recíproca).",
  rpps_anos: "Quantos anos de servidor estão na CTC que você quer usar.",
  ainda_na_condicao: "Se ainda trabalha nessa situação, o app conta o tempo até hoje.",
  cnae: "Código da atividade principal da empresa, no cartão CNPJ (7 dígitos).",
  atividade: "O que a empresa mais faz: comércio, indústria ou serviço. Define o anexo do Simples.",
  regime_atual: "Regime tributário de hoje: Simples Nacional, Lucro Presumido ou Lucro Real.",
  anexo_declarado: "Anexo do Simples usado no último PGDAS-D (I a V).",
  aliquota_aplicada: "Alíquota efetiva que saiu no último DAS (valor do DAS ÷ receita do mês).",
  receita_12m: "Soma do faturamento dos 12 meses anteriores (RBT12). Está no PGDAS-D.",
  receita_mes: "Faturamento do mês pelas notas emitidas.",
  folha_12m: "Soma de salários, pró-labore e FGTS dos últimos 12 meses. Define o Fator R.",
  iss_municipal: "Alíquota do ISS da sua cidade para a atividade (entre 2% e 5%).",
  icms_efetivo: "ICMS que de fato pesa nas vendas, em %. Seu contador tem esse número.",
  receita_monofasica_pct: "Parte das vendas com PIS/COFINS monofásico ou ICMS-ST, que pode ser tirada do DAS.",
  receita_exportacao_pct: "Parte da receita com exportação, que não paga PIS/COFINS nem ICMS.",
  margem_lucro: "Lucro real estimado sobre a receita, para comparar com o Lucro Presumido.",
  clientes: "Se vende mais para pessoa física ou para empresas. Afeta o crédito de IBS/CBS do cliente.",
  lucros_mes: "Maior valor de lucro pago a um sócio num único mês. Acima do limite novo pode haver retenção de IR.",
  compras_12m: "Compras e insumos dos últimos 12 meses que dão crédito de PIS/COFINS (só no Lucro Real).",
  cbs: "Valor da CBS que veio destacado na nota fiscal (reforma tributária).",
  ibs: "Valor do IBS que veio destacado na nota fiscal (reforma tributária).",
};
const DICA_TIPO: Record<string, string> = {
  data: "Digite no formato dia/mês/ano, por exemplo 05/03/2010.",
  moeda: "Digite só o valor, por exemplo 2.500,00.",
  competencia: "Mês e ano no formato MM/AAAA (ex.: 03/2024).",
};

// campos que o app consegue tirar da leitura do CNIS ou da carteira de trabalho (mais seguro do que digitar)
export const DO_DOC: Record<string, string> = {
  tempo_anos: "CNIS", tempo_meses: "CNIS", tempo_2019_anos: "CNIS", media_atual: "CNIS", nascimento: "CNIS", nit: "CNIS",
  contribuicao_atual: "CNIS", remuneracao: "CNIS", competencia: "CNIS", salario: "CNIS", media_indenizacao: "CNIS", outros_vinculos: "CNIS",
  empresa: "CNIS ou carteira", inicio: "CNIS ou carteira", fim: "CNIS ou carteira", funcao: "carteira", no_cnis: "CNIS", nome: "CNIS",
};
// só um balão de dica aberto por vez
let fecharAberto: (() => void) | null = null;

/** Campo do formulário em cartão: rótulo claro, ícone de dica e balão que abre ao tocar no campo. */
export function CampoForm({ c, v, set, testID, celula = false, onAuto }: { c: Campo; v: string; set: (x: string) => void; testID: string; celula?: boolean; onAuto?: () => void }) {
  const [dica, setDicaRaw] = useState(false);
  const fechar = useRef(() => setDicaRaw(false)).current;
  useEffect(() => () => { if (fecharAberto === fechar) fecharAberto = null; }, [fechar]);
  // abre fechando o balão de outro campo (no próprio evento, nunca durante a renderização)
  const setDica = (n: boolean) => {
    if (n) { if (fecharAberto && fecharAberto !== fechar) fecharAberto(); fecharAberto = fechar; }
    setDicaRaw(n);
  };
  const doc = onAuto && !celula ? DO_DOC[c.id] : undefined;
  const [foco, setFoco] = useState(false);
  const comoEscolher = c.opcoes ? ajudaDe(c.id, c.opcoes) : undefined;
  const texto = c.ajuda || DICAS[c.id] || DICA_TIPO[c.tipo] || (c.opcoes ? "Escolha a opção que mais combina com a sua situação. Se nenhuma servir exatamente, escolha a mais parecida." : undefined);
  const ok = String(v ?? "").trim() !== "";
  return (
    <View style={[s.campo, celula && s.celula, foco && s.campoFoco]} testID={`${testID}-box`}>
      <View style={s.topo}>
        {ok ? <MaterialCommunityIcons name="check-circle" size={18} color={colors.success} /> : null}
        <Text style={s.rot}>{c.rotulo}</Text>
        {texto ? (
          <Pressable testID={`${testID}-dica`} onPressIn={(e) => e.preventDefault?.()} onPress={() => setDica(!dica)} hitSlop={10} accessibilityRole="button" accessibilityLabel={`Dica: ${c.rotulo}`} accessibilityState={{ expanded: dica }} aria-expanded={dica} style={[s.ic, dica && s.icOn]}>
            <MaterialCommunityIcons name="lightbulb-on-outline" size={18} color={dica ? colors.onBrandPrimary : colors.brandPrimary} />
          </Pressable>
        ) : null}
      </View>
      {dica && texto ? (
        <View style={s.balao} testID={`${testID}-balao`}>
          <View style={s.seta} />
          <MaterialCommunityIcons name="lightbulb-on" size={20} color={colors.brandPrimary} />
          <Text style={s.balaoT}>{texto}</Text>
        </View>
      ) : null}
      {dica && comoEscolher ? <PainelAjuda a={comoEscolher} opcoes={c.opcoes || []} testID={testID} valor={v} onEscolher={(x) => { set(x); setDica(false); }} /> : null}
      {comoEscolher && !dica ? (
        <Pressable testID={`${testID}-nao-sei`} onPress={() => setDica(true)} style={s.naoSei} accessibilityRole="button">
          <MaterialCommunityIcons name="lightbulb-on-outline" size={16} color={colors.brandPrimary} />
          <Text style={s.naoSeiT}>Não sei qual escolher</Text>
        </Pressable>
      ) : null}
      {doc && !String(v ?? "").trim() ? (
        <Pressable testID={`${testID}-seguro`} onPress={onAuto} hitSlop={6} accessibilityRole="button" style={s.seguro}>
          <MaterialCommunityIcons name="shield-check-outline" size={18} color={colors.success} />
          <Text style={s.seguroT}>Mais seguro: preencher lendo o {doc}</Text>
        </Pressable>
      ) : null}
      {c.opcoes && dica && comoEscolher ? null : c.opcoes ? (
        <View style={s.chips}>
          {c.opcoes.map((o) => {
            const on = v === o.v;
            return (
              <Pressable key={o.v} testID={`${testID}-${o.v}`} onPress={() => { set(o.v); if (texto) setDica(false); }} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} style={[s.chip, on && s.chipOn]}>
                <MaterialCommunityIcons name={on ? "radiobox-marked" : "radiobox-blank"} size={20} color={on ? colors.onBrandPrimary : colors.muted} />
                <Text style={[s.chipT, on && { color: colors.onBrandPrimary }]}>{o.r}</Text>
              </Pressable>
            );
          })}
        </View>
      ) : (
        <TextInput testID={testID} value={v || ""} onChangeText={set} placeholder={MASCARA[c.tipo] || ""} placeholderTextColor={colors.muted}
          keyboardType={TECLADO[c.tipo] || "default"} multiline={c.tipo === "texto_longo"}
          onFocus={() => { setFoco(true); if (texto) setDica(true); }} onBlur={() => { setFoco(false); setTimeout(() => setDica(false), 200); }}
          style={[s.inp, foco && s.inpFoco, c.tipo === "texto_longo" && s.area]} />
      )}
    </View>
  );
}

const s = StyleSheet.create({
  campo: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  campoFoco: { borderColor: colors.brandPrimary },
  celula: { flexGrow: 1, flexBasis: 220, minWidth: 200 },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 32 },
  rot: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface, lineHeight: 22 },
  ic: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  icOn: { backgroundColor: colors.brandPrimary },
  balao: { flexDirection: "row", gap: spacing.xs, alignItems: "flex-start", padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary },
  seta: { position: "absolute", top: -7, right: 14, width: 14, height: 14, backgroundColor: colors.brandTertiary, transform: [{ rotate: "45deg" }] },
  balaoT: { flex: 1, fontSize: fontSize.sm, lineHeight: 21, color: colors.onSurface },
  inp: { minHeight: 52, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  inpFoco: { borderColor: colors.brandPrimary, borderWidth: 2, backgroundColor: colors.surface, ...(Platform.OS === "web" ? { outlineStyle: "none" } as any : {}) },
  area: { minHeight: 110, paddingTop: spacing.sm, textAlignVertical: "top" },
  seguro: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.success },
  seguroT: { fontSize: 14, fontWeight: "700", color: colors.success, flexShrink: 1 },
  naoSei: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  naoSeiT: { fontSize: 14, fontWeight: "700", color: colors.brandPrimary },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, maxWidth: "100%", flexShrink: 1, paddingVertical: spacing.xs, paddingHorizontal: spacing.sm, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, flexShrink: 1 },
});
