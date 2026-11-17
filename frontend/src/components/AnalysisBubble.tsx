import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import Animated, { useAnimatedStyle, useSharedValue, withRepeat, withSequence, withTiming } from "react-native-reanimated";
import { useEffect } from "react";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

/** Balão "Iniciar minha Análise" (grátis): leva aos contatos (se faltar) e depois às perguntas e documentos. */
export function AnalysisBubble({ hasTriage = false }: { hasTriage?: boolean }) {
  const router = useRouter();
  const { user } = useAuth();
  const scale = useSharedValue(1);
  useEffect(() => { scale.value = withRepeat(withSequence(withTiming(1.04, { duration: 700 }), withTiming(1, { duration: 700 })), -1); }, [scale]);
  const anim = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }] }));
  const go = () => router.push(hasTriage ? "/analysis" : (user as any)?.contact_complete ? "/(onboarding)/quiz" : { pathname: "/contact", params: { next: "analysis" } });

  return (
    <Animated.View style={anim}>
      <Pressable testID="analysis-bubble" onPress={go} style={styles.bubble}>
        <View style={styles.icon}><MaterialCommunityIcons name="file-search" size={34} color={colors.brandSecondary} /></View>
        <View style={{ flex: 1 }}>
          {hasTriage ? null : <View style={styles.free}><Text style={styles.freeText}>GRÁTIS</Text></View>}
          <Text style={styles.title}>{hasTriage ? "Minha Análise" : "Iniciar minha Análise"}</Text>
          <Text style={styles.sub}>{hasTriage ? "Veja seu resultado e escolha como seguir" : "É grátis e sem compromisso. Descubra seu direito em 2 minutos"}</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={32} color={colors.onBrandSecondary} />
      </Pressable>
      <View style={styles.tail} />
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 88, borderRadius: radius.lg, backgroundColor: colors.brandSecondary },
  icon: { width: 56, height: 56, borderRadius: 28, backgroundColor: colors.onBrandSecondary, alignItems: "center", justifyContent: "center" },
  title: { color: colors.onBrandSecondary, fontSize: fontSize.xl, fontWeight: "800" },
  sub: { color: colors.onBrandSecondary, fontSize: fontSize.sm, marginTop: 2 },
  free: { alignSelf: "flex-start", backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 2, marginBottom: 4 },
  freeText: { color: colors.onAccent, fontSize: 14, fontWeight: "900", letterSpacing: 1 },
  tail: { position: "absolute", bottom: -10, left: 40, width: 0, height: 0, borderLeftWidth: 12, borderRightWidth: 12, borderTopWidth: 12, borderLeftColor: "transparent", borderRightColor: "transparent", borderTopColor: colors.brandSecondary },
});
