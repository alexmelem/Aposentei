import { useEffect, useRef } from "react";
import { Animated, StyleSheet, View } from "react-native";
import { colors, radius, spacing } from "@/src/theme";

/** Blocos cinzas no lugar do conteúdo enquanto a tela carrega (evita a página aparecer por partes). */
export function Esqueleto({ wide, testID = "esqueleto" }: { wide?: boolean; testID?: string }) {
  const op = useRef(new Animated.Value(0.5)).current;
  useEffect(() => {
    const a = Animated.loop(Animated.sequence([
      Animated.timing(op, { toValue: 1, duration: 650, useNativeDriver: true }),
      Animated.timing(op, { toValue: 0.5, duration: 650, useNativeDriver: true }),
    ]));
    a.start();
    return () => a.stop();
  }, [op]);
  const B = ({ h, w = "100%", flex }: { h: number; w?: any; flex?: number }) => <Animated.View style={[s.b, { height: h, width: w, opacity: op }, flex ? { flex } : null]} />;
  return (
    <View style={s.root} testID={testID} accessibilityLabel="Carregando">
      <B h={28} w="55%" />
      <View style={[s.lin, !wide && { flexWrap: "wrap" }]}>
        {[0, 1, 2, 3].map((i) => <View key={i} style={wide ? { flex: 1 } : { width: "47%" }}><B h={86} /></View>)}
      </View>
      <View style={[s.lin, !wide && { flexDirection: "column" }]}>
        <View style={{ flex: 1, gap: spacing.sm }}><B h={180} /></View>
        <View style={{ flex: 1, gap: spacing.sm }}><B h={180} /></View>
      </View>
      <B h={120} />
    </View>
  );
}

const s = StyleSheet.create({
  root: { gap: spacing.md },
  lin: { flexDirection: "row", gap: spacing.md },
  b: { borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
});
