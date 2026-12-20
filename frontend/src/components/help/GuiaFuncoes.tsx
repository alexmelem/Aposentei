import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const TOPICOS: [string, string, string][] = [
  ["account-switch-outline", "Trocar de perfil", "Em Início ou no Meu escritório, toque em \"Trocar perfil\". Você troca entre pessoa física, escritório, contabilidade e empresa sem sair da conta e sem digitar a senha de novo."],
  ["credit-card-check-outline", "Uma assinatura por perfil", "Cada perfil (Aposentei! Jurídico, Contador e Empresa) tem a sua assinatura e os seus créditos; o 2º perfil sai com 10% e o 3º com 20% de desconto. Cada serviço com IA usa 1 crédito; os de cálculo não gastam crédito. Os créditos renovam todo mês e não acumulam."],
  ["view-grid-outline", "Serviços dos outros perfis", "Na tela de serviços aparecem primeiro os do seu perfil. Os dos outros ficam recolhidos em \"Serviços dos outros perfis\": abra e toque em Usar."],
  ["file-document-outline", "Ler o CNIS e a carteira", "Envie o CNIS ou a CTPS por foto (com moldura) ou PDF. O app preenche os campos sozinho e mostra cada dado para você confirmar. Se a leitura não trouxer os vínculos, toque em Ler de novo."],
  ["lightbulb-on-outline", "Não sei qual escolher", "Em toda escolha técnica (tipo de aposentadoria, grau do tempo especial, deficiência) toque na lâmpada: cada opção é explicada e, ao tocar na explicação, ela já fica escolhida."],
  ["chart-timeline-variant", "Simulação e pedido de benefício", "Comparamos todas as regras, inclusive as antigas (direito adquirido, proporcional, professor, rural e híbrida), com a data pelo dia do aniversário e o valor estimado. O tempo até 13/11/2019 vem do CNIS; meses sem contribuição depois da Reforma são avisados."],
  ["folder-account-outline", "Ficha do cliente (profissionais)", "Em Meu escritório > Clientes, abra o cliente: checklist de documentos com progresso, linha do tempo do CNIS com pendências por cor, salários mês a mês, pedido de acerto pronto e relatório de pendências em PDF."],
  ["key-chain-variant", "Código para o advogado", "O cliente gera um código de 6 dígitos em Conta > Levar meu caso a um advogado e escolhe o que compartilhar. O advogado digita o código em Meu escritório > Abrir caso de cliente por código e vê o cálculo e os documentos."],
  ["email-edit-outline", "Pedir suporte à equipe", "Em Ajuda e suporte > Mensagem para a equipe, escolha o assunto e escreva. A resposta aparece ali mesmo, em Meus pedidos."],
  ["monitor", "Usar no computador", "Abra o Aposentei! no navegador do computador com a mesma conta. A tela usa toda a largura, com mais colunas."],
];

/** Guia rápido das funções do app na página de apoio (recolhido por tema). */
export function GuiaFuncoes() {
  const [aberto, setAberto] = useState<number | null>(null);
  return (
    <View style={s.box} testID="help-guia">
      <Text style={s.h}>Como usar o app</Text>
      {TOPICOS.map(([icon, t, txt], i) => (
        <View key={t} style={s.item}>
          <Pressable testID={`help-guia-${i}`} onPress={() => setAberto(aberto === i ? null : i)} style={s.cab} accessibilityRole="button" accessibilityState={{ expanded: aberto === i }}>
            <MaterialCommunityIcons name={icon as any} size={22} color={colors.brandPrimary} />
            <Text style={s.t}>{t}</Text>
            <MaterialCommunityIcons name={aberto === i ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
          </Pressable>
          {aberto === i ? <Text style={s.p} testID={`help-guia-${i}-texto`}>{txt}</Text> : null}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginBottom: spacing.xs },
  item: { borderTopWidth: 1, borderTopColor: colors.divider, paddingVertical: spacing.xs, gap: spacing.xs },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
});
