import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Convite de equipe: o token é validado antes; só convite válido mostra escritório, papel e limite de acesso. */
export default function Convite() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, refresh } = useAuth() as any;
  const { token = "" } = useLocalSearchParams<{ token: string }>();
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [fim, setFim] = useState<{ t: string; ok: boolean } | null>(null);

  useEffect(() => { api<any>(`/convites/${encodeURIComponent(token)}`).then(setD).catch(() => setD({ estado: "invalido", texto: "Este convite expirou. Peça um novo convite ao administrador do escritório." })); }, [token]);

  const aceitar = async () => {
    if (!user) { await AsyncStorage.setItem("convite_pendente", token); if (d?.email) await AsyncStorage.setItem("convite_email", d.email); router.push("/(auth)/pin" as any); return; }
    setBusy(true);
    try { await api(`/convites/${encodeURIComponent(token)}/aceitar`, { method: "POST" }); if (refresh) await refresh(); setFim({ ok: true, t: `Você entrou no espaço ${d.escritorio}.` }); }
    catch (e: any) {
      let t = "Não foi possível aceitar agora.";
      try { t = JSON.parse(e.message).texto || t; } catch {}
      setFim({ ok: false, t });
    } finally { setBusy(false); }
  };
  const recusar = async () => { setBusy(true); await api(`/convites/${encodeURIComponent(token)}/recusar`, { method: "POST" }).catch(() => {}); setBusy(false); setFim({ ok: true, t: "Convite recusado." }); };

  return (
    <ScrollView style={s.root} contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]}>
      <Logo size={40} horizontal />
      {!d ? <ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.xl }} /> : d.estado !== "valido" ? (
        <View style={{ gap: spacing.md }} testID="convite-invalido">
          <Text style={s.h1} accessibilityRole="header">Convite indisponível</Text>
          <Text style={s.lead}>{d.texto}</Text>
          <Text style={s.small}>Código {d.codigo || "TR-06"}</Text>
          <Pressable onPress={() => router.replace("/" as any)} style={s.ghost} accessibilityRole="button"><Text style={s.ghostT}>Voltar ao início</Text></Pressable>
        </View>
      ) : fim ? (
        <View style={{ gap: spacing.md }} testID="convite-fim">
          <Text style={[s.lead, { color: fim.ok ? colors.onSurface : colors.error }]}>{fim.t}</Text>
          <Pressable testID="convite-continuar" onPress={() => router.replace((fim.ok ? "/escritorio" : "/(auth)/pin") as any)} style={s.btn} accessibilityRole="button">
            <Text style={s.btnT}>{fim.ok ? "Continuar" : "Entrar com outro contato"}</Text>
          </Pressable>
        </View>
      ) : (
        <View style={{ gap: spacing.lg }} testID="convite-cartao">
          <Text style={s.h1} accessibilityRole="header">Convite para a equipe</Text>
          <View style={s.card}>
            <Text style={s.escr} testID="convite-escritorio">{d.escritorio}</Text>
            <Text style={s.lead}>{d.convidado_por} convidou você para este espaço.</Text>
            <View style={s.sep} />
            <Linha k="Papel" v={d.papel} />
            <Linha k="Válido até" v={new Date(d.valido_ate).toLocaleDateString("pt-BR")} />
            <Linha k="Para o e-mail" v={d.email} />
            <View style={s.sep} />
            <Text style={s.k}>O QUE VOCÊ VAI ACESSAR</Text>
            {d.acessos.map((a: string) => <Text key={a} style={s.lead}>• {a}</Text>)}
            <Text style={[s.small, { marginTop: spacing.sm }]}>{d.limite}</Text>
          </View>
          <Pressable testID="convite-aceitar" disabled={busy} onPress={aceitar} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
            <Text style={s.btnT}>{user ? "Aceitar convite" : "Entrar e aceitar"}</Text>
          </Pressable>
          <Pressable testID="convite-recusar" disabled={busy} onPress={recusar} style={s.ghost} accessibilityRole="button"><Text style={s.ghostT}>Recusar</Text></Pressable>
        </View>
      )}
    </ScrollView>
  );
}

function Linha({ k, v }: { k: string; v: string }) {
  return <View style={s.linha}><Text style={s.small}>{k}</Text><Text style={s.v}>{v}</Text></View>;
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.lg, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 560, alignSelf: "center" },
  h1: { fontSize: 32, lineHeight: 40, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  card: { padding: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.xs },
  escr: { fontSize: 26, fontWeight: "800", color: colors.onSurface },
  sep: { height: 1, backgroundColor: colors.divider, marginVertical: spacing.sm },
  linha: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", gap: spacing.sm, minHeight: 32, alignItems: "center" },
  v: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  k: { fontSize: 14, fontWeight: "600", letterSpacing: 1.2, color: colors.muted },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  ghost: { minHeight: 56, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurface, alignItems: "center", justifyContent: "center" },
  ghostT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
});
