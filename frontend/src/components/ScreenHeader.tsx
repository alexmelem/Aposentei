import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

export function ScreenHeader({ title, onBack, noBack = false, acao }: { title: string; onBack?: () => void; noBack?: boolean; acao?: { texto: string; icone: string; onPress: () => void; testID: string } }) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  const back = onBack || (() => (router.canGoBack() ? router.back() : router.replace(user?.role === "admin" ? "/admin" : "/(tabs)")));
  return (
    <View style={[styles.wrap, { paddingTop: insets.top + spacing.xs }]}>
      <View style={styles.linha}>
        {noBack ? <View /> : (
          <Pressable testID="header-back" onPress={back} style={styles.back} hitSlop={10}>
            <MaterialCommunityIcons name="arrow-left" size={30} color={colors.onSurface} />
            <Text style={styles.backText}>Voltar</Text>
          </Pressable>
        )}
        {acao ? (
          <Pressable testID={acao.testID} onPress={acao.onPress} style={styles.acao} accessibilityRole="button" hitSlop={6}>
            <MaterialCommunityIcons name={acao.icone as any} size={22} color={colors.brandPrimary} />
            <Text style={styles.acaoT}>{acao.texto}</Text>
          </Pressable>
        ) : null}
      </View>
      <Text style={styles.title} numberOfLines={2}>{title}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { paddingHorizontal: spacing.md, paddingBottom: spacing.sm, backgroundColor: colors.surface, borderBottomWidth: 1, borderBottomColor: colors.border },
  linha: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  acao: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, paddingHorizontal: spacing.xs },
  acaoT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  back: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 48, alignSelf: "flex-start" },
  backText: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
});
