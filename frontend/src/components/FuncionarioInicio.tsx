import { useEffect } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const sessao = { abriu: false };

/** Início de quem escolheu "Sou funcionário": abre a Área do Funcionário uma vez por sessão e deixa um atalho grande. */
export function FuncionarioInicio() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  useEffect(() => { if (!sessao.abriu) { sessao.abriu = true; router.push("/portal-funcionario" as any); } }, [router]);
  return (
    <View style={[s.root, { paddingTop: insets.top + spacing.lg }]} testID="funcionario-inicio">
      <Text style={s.h}>Olá!</Text>
      <Pressable testID="funcionario-abrir" onPress={() => router.push("/portal-funcionario" as any)} style={s.card} accessibilityRole="button">
        <MaterialCommunityIcons name="fingerprint" size={40} color={colors.onBrand} />
        <View style={{ flex: 1 }}>
          <Text style={s.t}>Área do Funcionário</Text>
          <Text style={s.p}>Bater o ponto, holerites, férias, informes e PPP</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={28} color={colors.onBrand} />
      </Pressable>
      <Pressable testID="funcionario-trocar-perfil" onPress={() => router.push("/perfil-inicial" as any)} style={s.link} accessibilityRole="button">
        <Text style={s.linkT}>Usar o app de outro jeito (trocar de perfil)</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary, paddingHorizontal: spacing.lg, gap: spacing.md },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandPrimary, minHeight: 96 },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrand },
  p: { fontSize: fontSize.sm, color: colors.onBrand },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.sm },
});
