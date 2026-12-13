import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import AsyncStorage from "@react-native-async-storage/async-storage";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { msgErro } from "@/src/utils/erro";

const br = (d: string) => d.split("-").reverse().join("/");

/** Link da campanha: mostra o serviço grátis e libera com um toque (uma vez por CPF). */
export default function Campanha() {
  const { code } = useLocalSearchParams<{ code: string }>();
  const { user } = useAuth() as any;
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [c, setC] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api(`/campanhas/${code}`).then(setC).catch((e) => setErr(msgErro(e, "Esta campanha não está ativa."))); }, [code]);
  const resgatar = async () => {
    if (!user) {  // guarda o código: depois de entrar, a pessoa volta para este link
      await AsyncStorage.setItem("campanha_pendente", String(code));
      router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any);
      return;
    }
    setBusy(true); setErr("");
    try {
      const r = await api<any>(`/campanhas/${code}/resgatar`, { method: "POST" });
      await AsyncStorage.removeItem("campanha_pendente");
      router.replace({ pathname: "/servico/[slug]", params: { slug: r.slug } } as any);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível liberar agora. Tente de novo.")); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title="Campanha grátis" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        {!c && !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
        {c ? (
          <View style={s.card} testID="campanha-card">
            <MaterialCommunityIcons name="gift-outline" size={40} color={colors.brandPrimary} />
            <Text style={s.h}>{c.nome}</Text>
            <Text style={s.serv}>{c.servico_nome}</Text>
            {c.resumo ? <Text style={s.p}>{c.resumo}</Text> : null}
            <Text style={s.p}>Grátis por <Text style={s.b}>{c.dias_acesso} dias</Text> depois de liberar. Resgate até <Text style={s.b}>{br(c.fim)}</Text>{c.vagas_restantes != null ? ` · ${c.vagas_restantes} vaga(s)` : ""}. Uma vez por CPF.</Text>
            <Pressable onPress={resgatar} disabled={busy} style={s.cta} accessibilityRole="button" testID="campanha-resgatar">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>{user ? "Usar grátis agora" : "Criar conta e usar grátis"}</Text>}
            </Pressable>
          </View>
        ) : null}
        {err ? <Text style={s.err} testID="campanha-erro">{err}</Text> : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surface, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "flex-start" },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  serv: { fontSize: fontSize.lg, fontWeight: "700", color: colors.brandPrimary },
  p: { fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
  b: { fontWeight: "800" },
  cta: { alignSelf: "stretch", minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  err: { fontSize: fontSize.base, color: colors.error, fontWeight: "700" },
});
