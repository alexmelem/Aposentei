import { ReactNode, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Telas profissionais: só abrem para quem tem vínculo ativo com um espaço (do tipo pedido, se houver). Equipe interna passa direto. */
export function SoProfissional({ children, kinds }: { children: ReactNode; kinds?: string[] }) {
  const { user } = useAuth();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const staff = user?.role === "admin" || (user as any)?.real_role === "admin";
  const [ok, setOk] = useState<boolean | null>(staff ? true : null);
  useEffect(() => {
    if (staff) return;
    api<any[]>("/offices/mine").then((m) => setOk((m || []).some((o) => !kinds || kinds.includes(o.kind)))).catch(() => setOk(false));
  }, [staff, kinds?.join(",")]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (ok) return <>{children}</>;
  if (ok === null) return <View style={[s.root, { justifyContent: "center" }]}><ActivityIndicator color={colors.brandPrimary} /></View>;
  return (
    <View style={[s.root, { paddingTop: insets.top + spacing.xl }]} testID="so-profissional">
      <MaterialCommunityIcons name="briefcase-outline" size={48} color={colors.brandPrimary} />
      <Text style={s.h}>Esta área é para profissionais</Text>
      <Text style={s.p}>Ela é usada por escritórios, contadores e empresas com espaço no Aposentei!. Seus serviços estão na tela inicial.</Text>
      <Pressable testID="so-profissional-inicio" onPress={() => router.replace("/(tabs)" as any)} style={s.btn} accessibilityRole="button">
        <Text style={s.btnT}>Voltar ao início</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface, alignItems: "center", gap: spacing.md, paddingHorizontal: spacing.lg },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  p: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted, textAlign: "center", maxWidth: 480 },
  btn: { minHeight: 52, paddingHorizontal: spacing.xl, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
