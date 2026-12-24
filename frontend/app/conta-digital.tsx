import { ScrollView, StyleSheet, View } from "react-native";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PainelConta } from "@/src/components/conta/PainelConta";
import { colors, spacing } from "@/src/theme";

/** Conta Digital em página própria (o Financeiro mostra o mesmo painel embutido). */
export default function ContaDigital() {
  return (
    <View style={s.root}>
      <ScreenHeader title="Conta Digital" />
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled"><PainelConta /></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
});
