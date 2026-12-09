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
