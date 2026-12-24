import { Children, Fragment, ReactNode, isValidElement } from "react";
import { ActivityIndicator, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import { spacing } from "@/src/theme";

/** Marca um item que ocupa a linha inteira dentro de <Blocos> (cabeçalhos, painéis grandes). */
export function Largo({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

// <>…</> é aberto (cada item vira um bloco); textos soltos, buscas e carregando ocupam a linha inteira
const abrir = (ch: ReactNode): ReactNode[] => Children.toArray(ch).flatMap((c) => (isValidElement(c) && c.type === Fragment ? abrir((c.props as any).children) : [c]));
const LARGOS: any[] = [Largo, Text, TextInput, ActivityIndicator];

/** Web/tablet larga: cada cartão da aba vira um bloco lado a lado (2 ou 3 colunas), em vez de ocupar a tela inteira.
 *  No celular, continua uma coluna só. Um bloco sozinho na linha ocupa a largura toda. */
export function Blocos({ children, min = 540 }: { children: ReactNode; min?: number }) {
  const { width } = useWindowDimensions();
  const itens = abrir(children);
  if (width < 1100) return <>{itens}</>;
  return (
    <View style={s.grade} testID="blocos-web">
      {itens.map((c, i) => <View key={i} style={[s.bloco, isValidElement(c) && LARGOS.includes(c.type) ? { flexBasis: "100%" } : { flexBasis: min }]}>{c}</View>)}
    </View>
  );
}

const s = StyleSheet.create({
  grade: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md, alignItems: "flex-start" },
  bloco: { flexGrow: 1, flexShrink: 1, minWidth: 0, gap: spacing.md },
});
