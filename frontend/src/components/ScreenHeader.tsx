import { Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { LogoMark } from "@/src/components/LogoMark";
import { StatusBar } from "expo-status-bar";

export function ScreenHeader({ title, onBack, noBack = false, acao }: { title: string; onBack?: () => void; noBack?: boolean; acao?: { texto: string; icone: string; onPress: () => void; testID: string } }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  const largo = useWindowDimensions().width >= 768;
  const back = onBack || (() => (router.canGoBack() ? router.back() : router.replace(user?.role === "admin" ? "/admin" : "/(tabs)")));
  // Guia de telas, faixa 1: barra azul com logo pequeno (ou voltar), título numa linha e no máximo dois ícones à direita.
  return (
    <View style={[styles.wrap, { paddingTop: insets.top + spacing.xs }]}>
      <StatusBar style="light" />
      {noBack ? <LogoMark size={30} /> : (
        <Pressable testID="header-back" onPress={back} style={styles.icone} hitSlop={10} accessibilityRole="button" accessibilityLabel="Voltar">
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onHeader} />
        </Pressable>
      )}
      <Text style={styles.title} numberOfLines={1} accessibilityRole="header">
        {largo ? <><Text>APOSENT</Text><Text style={styles.ei}>EI!</Text><Text> · </Text></> : null}{title}
      </Text>
      {acao ? (
        <Pressable testID={acao.testID} onPress={acao.onPress} style={styles.icone} accessibilityRole="button" accessibilityLabel={acao.texto} hitSlop={6}>
          <MaterialCommunityIcons name={acao.icone as any} size={26} color={colors.onHeader} />
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 60, paddingHorizontal: spacing.md, paddingBottom: spacing.xs, backgroundColor: colors.header, borderBottomWidth: 3, borderBottomColor: colors.headerAccent },
  icone: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  title: { flex: 1, fontSize: 20, fontWeight: "800", color: colors.onHeader },
  ei: { color: colors.headerAccent },
});
