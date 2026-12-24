import { Children, ReactNode, isValidElement } from "react";
import { StyleSheet, View, useWindowDimensions } from "react-native";
import { spacing } from "@/src/theme";

/** Marca um item que ocupa a linha inteira dentro de <Blocos> (cabeçalhos, painéis grandes). */
export function Largo({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

/** Web/tablet larga: cada cartão da aba vira um bloco lado a lado (2 ou 3 colunas), em vez de ocupar a tela inteira.
 *  No celular, continua uma coluna só. Um bloco sozinho na linha ocupa a largura toda. */
export function Blocos({ children, min = 540 }: { children: ReactNode; min?: number }) {
  const { width } = useWindowDimensions();
  const itens = Children.toArray(children);
  if (width < 1100) return <>{itens}</>;
  return (
    <View style={s.grade} testID="blocos-web">
      {itens.map((c, i) => <View key={i} style={[s.bloco, isValidElement(c) && c.type === Largo ? { flexBasis: "100%" } : { flexBasis: min }]}>{c}</View>)}
    </View>
  );
}

const s = StyleSheet.create({
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md, alignItems: "flex-start" },
  bloco: { flexGrow: 1, flexShrink: 1, minWidth: 0, gap: spacing.md },
});
