import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { MarcaEscritorio } from "@/src/components/office/MarcaEscritorio";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Convite do escritório: o cliente entra (ou cria a conta) e aceita; o caso fica ligado ao escritório, sem código. */
export default function ConviteClientePagina() {
  const { token } = useLocalSearchParams<{ token: string }>();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { user, refresh } = useAuth() as any;
  const [c, setC] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api<any>(`/convite-cliente/${token}`).then(setC).catch(() => setC(false)); }, [token]);
  const entrar = async () => { await AsyncStorage.setItem("apos_login", `/convite-cliente/${token}`).catch(() => {}); router.push("/(auth)/pin" as any); };
  const aceitar = async () => {
    setBusy(true); setErr(null);
    try { await api(`/convite-cliente/${token}/aceitar`, { method: "POST" }); if (refresh) await refresh(); router.replace("/(tabs)" as any); }
    catch (e: any) { const f = String(e?.message || "").match(/"texto":\s*"([^"]+)"/); setErr(f ? f[1] : "Não foi possível aceitar agora. Tente de novo."); }
    finally { setBusy(false); }
  };
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg }]} testID="convite-cliente-pagina">
      <Logo size={44} horizontal />
      {c === null ? <ActivityIndicator color={colors.brandPrimary} /> : c === false ? (
        <Text style={[s.lead, { color: colors.error }]} testID="convite-invalido">Convite inválido ou vencido. Peça um novo ao escritório.</Text>
      ) : (<>
        <MarcaEscritorio marca={c.marca} legenda="Escritório que cuida do seu caso" testID="convite-marca" />
        <Text style={s.h1}>{c.escritorio} convidou você</Text>
        <Text style={s.lead}>{c.cliente ? `${c.cliente.split(" ")[0]}, ` : ""}com o convite você envia os documentos pelo app e acompanha o seu caso.</Text>
        <View style={s.card}>
          <Text style={s.t}>Ao aceitar, o escritório passa a ver:</Text>
          {c.compartilha.map((x: string) => <View key={x} style={s.row}><MaterialCommunityIcons name="check-circle-outline" size={22} color={colors.success} /><Text style={s.p}>{x}</Text></View>)}
          <Text style={s.p}>Você pode cancelar o acesso quando quiser, em Conta.</Text>
        </View>
        {user ? (
          <Pressable testID="convite-aceitar" onPress={aceitar} disabled={busy} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Aceitar o convite</Text>}
          </Pressable>
        ) : (
          <Pressable testID="convite-entrar" onPress={entrar} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Entrar ou criar meu acesso</Text></Pressable>
        )}
        {err ? <Text style={[s.p, { color: colors.error }]} testID="convite-erro">{err}</Text> : null}
      </>)}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  h1: { fontSize: 28, lineHeight: 36, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
