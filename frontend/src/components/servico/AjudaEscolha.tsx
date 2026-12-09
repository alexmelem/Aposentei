import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Ajuda = { intro: string; itens: Record<string, string> };

/** Como escolher: explicação de cada opção técnica (quem tem direito, requisitos e exemplo), para quem não sabe qual marcar. */
export const AJUDA_OPCOES: Record<string, Ajuda | Ajuda[]> = {
  beneficio: {
    intro: "Não sabe qual é a sua? Veja quem se encaixa em cada uma. Na dúvida, escolha \"Aposentadoria (regras de transição)\": o app compara todas as regras e mostra a melhor.",
    itens: {
      idade: "Para quem tem 62 anos (mulher) ou 65 (homem) e pelo menos 15 anos de contribuição. Ex.: trabalhou com carteira e pagou carnê por 16 anos e já tem 65 anos.",
      tempo: "Para quem contribuiu muitos anos (cerca de 30 mulher / 35 homem), mesmo sem a idade final. O app testa pontos, idade progressiva, pedágios e o direito adquirido antes de 13/11/2019.",
      professor: "Só para professor(a) de educação infantil, ensino fundamental ou médio, com tempo em sala de aula (ou direção/coordenação na escola). Professor universitário não entra.",
      rural: "Para quem trabalhou na roça, pesca ou extrativismo em regime de família (segurado especial), sem empregados. Idade: 55 (mulher) ou 60 (homem) e 15 anos de atividade rural. Recebe 1 salário mínimo.",
      hibrida: "Para quem tem tempo na roça E tempo urbano (carteira ou carnê). Soma os dois para chegar aos 15 anos, com 62 (mulher) ou 65 (homem) de idade.",
      pcd: "Para quem trabalhou com deficiência física, mental, intelectual ou sensorial (ex.: visão monocular, surdez, amputação). O grau (leve, moderado ou grave) é avaliado pelo INSS e reduz o tempo exigido.",
      especial: "Para quem trabalhou exposto a risco à saúde: ruído alto, calor, produtos químicos, hospital, eletricidade, mina. Precisa de PPP da empresa (ou função anotada na carteira até 28/04/1995).",
      incapacidade: "Para quem está doente ou acidentado e não consegue trabalhar (antigo auxílio-doença ou aposentadoria por invalidez). Precisa de laudo médico.",
      pensao: "Para dependentes (cônjuge, companheiro, filhos) de quem faleceu e era segurado do INSS ou aposentado.",
      maternidade: "Para quem teve filho, adotou ou sofreu aborto não criminoso, sendo segurada do INSS (empregada, MEI, autônoma, desempregada no período de graça).",
      bpc: "Benefício de 1 salário mínimo para idoso com 65 anos ou pessoa com deficiência de família de baixa renda, mesmo sem ter contribuído. Precisa do Cadastro Único.",
    },
  },
  categoria: [{
    intro: "Escolha como você trabalhava no dia do acidente: isso define se há direito ao auxílio-acidente (Lei 8.213/1991, art. 18, § 1º).",
    itens: {
      empregado: "Tinha carteira assinada (CLT), inclusive em contrato temporário ou de experiência. Tem direito.",
      domestico: "Trabalhava em casa de família com carteira (doméstica, caseiro, babá, cuidador). Tem direito desde 2015 (LC 150/2015).",
      avulso: "Trabalhava por sindicato ou órgão gestor sem vínculo fixo (ex.: estivador, trabalhador de porto). Tem direito.",
      especial: "Trabalhava na roça, pesca ou extrativismo com a família, sem empregados (segurado especial). Tem direito.",
      individual: "Autônomo, MEI ou dono de empresa pagando o próprio INSS. A lei não dá auxílio-acidente para essa categoria.",
      facultativo: "Pagava INSS sem trabalhar (estudante, dona de casa). A lei não dá auxílio-acidente para essa categoria.",
    },
  }, {
    intro: "Escolha como você paga (ou vai pagar) o INSS. O código da guia e a alíquota mudam conforme a categoria.",
    itens: {
      socio_20: "Sócio da empresa que recebe pró-labore e recolhe por conta própria: 20% sobre o pró-labore (código 1007).",
      ci_20: "Autônomo que presta serviço por conta própria: 20% sobre o que ganha, conta para todas as aposentadorias (código 1007).",
      ci_11: "Autônomo que trabalha sozinho, sem prestar serviço a empresa: 11% do salário mínimo. Não conta para a aposentadoria por tempo (código 1163).",
      fac_20: "Não trabalha, mas quer contribuir (estudante, dona de casa): 20%, conta para todas as aposentadorias (código 1406).",
      fac_11: "Não trabalha e paga 11% do salário mínimo. Não conta para a aposentadoria por tempo (código 1473).",
      baixa_renda: "Dona(o) de casa de família de baixa renda inscrita no CadÚnico, sem renda própria: 5% do salário mínimo (código 1929).",
    },
  }],
  categoria_simulador: {
    intro: "Escolha o tipo que combina com o seu trabalho. Na dúvida, use \"Comum\": vale para a maioria das pessoas.",
    itens: {
      geral: "Trabalho com carteira, MEI, autônomo ou facultativo, sem risco à saúde. É a regra da maioria.",
      especial: "Trabalho com ruído alto, calor, químicos, hospital, eletricidade ou mina, comprovado por PPP.",
      professor: "Professor(a) de educação infantil, fundamental ou médio, com tempo em sala de aula.",
      pcd: "Trabalhou com deficiência (avaliada pelo INSS): o tempo exigido é menor.",
      rural: "Trabalho na roça, pesca ou extrativismo em família (segurado especial).",
      servidor: "Servidor público efetivo da União, com regime próprio de previdência.",
    },
  },
  grau_especial: {
    intro: "O tempo exigido depende do risco. Confira no PPP o agente nocivo (campo 15) ou pergunte ao RH.",
    itens: {
      "25": "Ruído acima do limite, calor, produtos químicos, agentes biológicos (hospital, laboratório), eletricidade acima de 250 V, vigilante armado.",
      "20": "Exposição a amianto ou trabalho em mina de superfície.",
      "15": "Trabalho em mina subterrânea, na frente de trabalho (escavação).",
    },
  },
  grau_deficiencia: {
    intro: "A perícia médica e social do INSS avalia o grau pelo Índice de Funcionalidade.",
    itens: {
      leve: "Consegue fazer quase tudo sozinho, com pequenas adaptações (ex.: visão monocular, perda parcial da audição). Exige 28 anos (mulher) ou 33 (homem).",
      moderada: "Precisa de adaptações ou ajuda em parte das tarefas (ex.: amputação de membro, cadeira de rodas com autonomia). Exige 24 anos (mulher) ou 29 (homem).",
      grave: "Depende de outras pessoas para muitas tarefas (ex.: cegueira total, paralisia). Exige 20 anos (mulher) ou 25 (homem).",
    },
  },
  sexo: { intro: "As regras de idade e tempo são diferentes.", itens: { m: "Homem: idade e tempo maiores (65 anos / 35 de contribuição na regra geral).", f: "Mulher: idade e tempo menores (62 anos / 30 de contribuição na regra geral)." } },
};

/** A ajuda certa para o campo: a que explica todas as opções dele (o mesmo nome de campo pode ter opções diferentes em cada serviço). */
export function ajudaDe(id: string, opcoes: { v: string }[]): Ajuda | undefined {
  const cand = AJUDA_OPCOES[id];
  return (Array.isArray(cand) ? cand : cand ? [cand] : []).find((a) => opcoes.length > 0 && opcoes.every((o) => a.itens[o.v]));
}

/** Botão de lâmpada com o painel "Como escolher" (opções com detalhe). */
export function AjudaEscolha({ id, opcoes, testID, valor, onEscolher }: { id: string; opcoes: { v: string; r: string }[]; testID: string; valor?: string; onEscolher?: (v: string) => void }) {
  const [on, setOn] = useState(false);
  const a = ajudaDe(id, opcoes);
  if (!a) return null;
  return (
    <View style={{ gap: spacing.xs }}>
      <Pressable testID={`${testID}-ajuda`} onPress={() => setOn(!on)} style={[s.btn, on && s.btnOn]} accessibilityRole="button" accessibilityState={{ expanded: on }} aria-expanded={on}>
        <MaterialCommunityIcons name="lightbulb-on-outline" size={18} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
        <Text style={[s.btnT, on && { color: colors.onBrandPrimary }]}>{on ? "Fechar a ajuda" : "Não sei qual escolher"}</Text>
      </Pressable>
      {on ? <PainelAjuda a={a} opcoes={opcoes} testID={testID} valor={valor} onEscolher={onEscolher ? (v) => { onEscolher(v); setOn(false); } : undefined} /> : null}
    </View>
  );
}

/** Dica curta de um campo técnico: lâmpada que abre o texto (para campos fora do formulário padrão). */
export function DicaCampo({ texto, testID }: { texto: string; testID: string }) {
  const [on, setOn] = useState(false);
  return (
    <View style={{ gap: spacing.xs }}>
      <Pressable testID={`${testID}-dica`} onPress={() => setOn(!on)} style={[s.btn, on && s.btnOn]} accessibilityRole="button" accessibilityState={{ expanded: on }} aria-expanded={on}>
        <MaterialCommunityIcons name="lightbulb-on-outline" size={18} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
        <Text style={[s.btnT, on && { color: colors.onBrandPrimary }]}>{on ? "Fechar a dica" : "Como saber?"}</Text>
      </Pressable>
      {on ? <View style={s.painel} testID={`${testID}-dica-texto`}><Text style={s.txt}>{texto}</Text></View> : null}
    </View>
  );
}

/** Lista "como escolher": cada explicação é um cartão; tocar nele já escolhe a opção (sem rolar até os botões). */
export function PainelAjuda({ a, opcoes, testID, valor, onEscolher }: { a: Ajuda; opcoes: { v: string; r: string }[]; testID: string; valor?: string; onEscolher?: (v: string) => void }) {
  return (
    <View style={s.painel} testID={`${testID}-como-escolher`}>
      <Text style={s.intro}>{a.intro}{onEscolher ? " Toque na que combina com você." : ""}</Text>
      {opcoes.filter((o) => a.itens[o.v]).map((o) => {
        const on = valor === o.v;
        return (
          <Pressable key={o.v} testID={`${testID}-explica-${o.v}`} disabled={!onEscolher} onPress={() => onEscolher?.(o.v)} accessibilityRole={onEscolher ? "radio" : undefined}
            accessibilityState={{ checked: on }} style={({ pressed }) => [s.item, onEscolher && s.itemToque, on && s.itemOn, pressed && { opacity: 0.85 }]}>
            <View style={s.itemTopo}>
              {onEscolher ? <MaterialCommunityIcons name={on ? "radiobox-marked" : "radiobox-blank"} size={20} color={on ? colors.brandPrimary : colors.muted} /> : null}
              <Text style={[s.nome, { flex: 1 }]}>{o.r}</Text>
            </View>
            <Text style={s.txt}>{a.itens[o.v]}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  btnOn: { backgroundColor: colors.brandPrimary },
  btnT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  painel: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary },
  intro: { fontSize: fontSize.sm, lineHeight: 21, color: colors.onSurface, fontWeight: "600" },
  item: { gap: 2, paddingTop: spacing.xs, borderTopWidth: 1, borderTopColor: colors.border },
  itemToque: { padding: spacing.sm, borderTopWidth: 0, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, minHeight: 48 },
  itemOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  itemTopo: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  nome: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  txt: { fontSize: 13, lineHeight: 19, color: colors.onSurface },
});
