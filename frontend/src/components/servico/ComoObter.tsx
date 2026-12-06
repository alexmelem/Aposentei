import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export type Passo = { titulo: string; passos: string[] };

/** Explicação retrátil: fechada mostra só o título, para não poluir a tela. */
export function ComoObter({ titulo, itens, testID }: { titulo: string; itens: Passo[]; testID: string }) {
  const [aberto, setAberto] = useState(false);
  return (
    <View style={s.box} testID={testID}>
      <Pressable testID={`${testID}-toggle`} onPress={() => setAberto(!aberto)} style={s.head} accessibilityRole="button" accessibilityState={{ expanded: aberto }}>
        <MaterialCommunityIcons name="help-circle-outline" size={22} color={colors.brandPrimary} />
        <Text style={s.t}>{titulo}</Text>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.muted} />
      </Pressable>
      {aberto ? itens.map((it) => (
        <View key={it.titulo} style={{ gap: 4 }} testID={`${testID}-conteudo`}>
          <Text style={s.st}>{it.titulo}</Text>
          {it.passos.map((p, i) => <Text key={i} style={s.p}>{i + 1}. {p}</Text>)}
        </View>
      )) : null}
    </View>
  );
}

export const COMO_CNIS: Passo = { titulo: "CNIS com remunerações", passos: [
  "Entre no Meu INSS (site meu.inss.gov.br ou aplicativo) com a sua conta gov.br.",
  "Toque em “Extrato de Contribuição (CNIS)”.",
  "Escolha “Relações Previdenciárias e Remunerações” (com os salários), não só a versão resumida.",
  "Toque em “Baixar PDF” e envie esse arquivo aqui no app.",
] };
export const COMO_CTPS: Passo = { titulo: "Carteira de Trabalho", passos: [
  "Carteira digital: abra o aplicativo Carteira de Trabalho Digital (gov.br), vá em “Contratos” e salve ou tire print de cada contrato.",
  "Carteira de papel: fotografe a página da foto, a de qualificação e cada página de contrato (entrada e saída), com boa luz e a folha inteira.",
  "Envie as fotos ou o PDF aqui no app, como “Carteira de Trabalho”.",
] };

const s = StyleSheet.create({
  box: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.sm, backgroundColor: colors.surfaceSecondary },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  st: { fontSize: 15, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 14, lineHeight: 21, color: colors.muted },
});
