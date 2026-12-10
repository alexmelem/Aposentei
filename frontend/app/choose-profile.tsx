import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, setActAs } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

type P = { key: string; kind: "admin" | "doctor" | "lawyer" | "user"; title: string; sub: string };
const ICON: Record<P["kind"], string> = { admin: "shield-account", doctor: "stethoscope", lawyer: "scale-balance", user: "account" };
const HOME: Record<P["kind"], string> = { admin: "/admin", doctor: "/(tabs)", lawyer: "/(tabs)", user: "/(tabs)" };  // perfis de médico e advogado saíram do app

/** Depois do login: quem é da equipe, médico ou advogado escolhe em qual perfil entrar. A equipe pode entrar em todos. */
export default function ChooseProfile() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { refresh, signOut } = useAuth();
  const [rows, setRows] = useState<P[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [loadErr, setLoadErr] = useState(false);
  const load = () => { setLoadErr(false); setRows(null); api<{ profiles: P[] }>("/auth/profiles").then((r) => setRows(r.profiles.filter((p) => p.kind === "admin" || p.kind === "user"))).catch(() => { setRows([]); setLoadErr(true); }); };
  useEffect(load, []);

  const pick = async (p: P) => {
    setBusy(p.key); setErr(null);
    await setActAs(p.key || "self");
    try { await refresh(); router.replace(HOME[p.kind] as any); }
    catch { await setActAs(null); setErr("Não foi possível entrar nesse perfil. Tente de novo."); }
    finally { setBusy(null); }
  };

  return (
    <ScrollView style={styles.root} contentContainerStyle={[styles.body, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.lg }]} testID="choose-profile">
      <Text style={styles.h}>Como você quer entrar?</Text>
      <Text style={styles.sub}>Você pode trocar de perfil depois, sem sair da conta.</Text>
      {!rows ? <ActivityIndicator color={colors.brandPrimary} /> : rows.map((p) => (
        <Pressable key={p.key || "self"} testID={`profile-${p.key || "self"}`} disabled={!!busy} onPress={() => pick(p)} style={styles.row} accessibilityRole="button">
          <View style={styles.icon}><MaterialCommunityIcons name={ICON[p.kind] as any} size={26} color={colors.brandPrimary} /></View>
          <View style={{ flex: 1 }}>
            <Text style={styles.title}>{p.title}</Text>
            <Text style={styles.small}>{p.sub}</Text>
          </View>
          {busy === p.key ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="chevron-right" size={24} color={colors.muted} />}
        </Pressable>
      ))}
      {err ? <Text style={styles.err} testID="choose-profile-error">{err}</Text> : null}
      {loadErr ? (<>
        <Text style={styles.err} testID="choose-profile-load-error">Não foi possível carregar os seus perfis. Verifique a internet.</Text>
        <Pressable testID="choose-profile-retry" onPress={load} style={styles.out}><Text style={styles.outT}>Tentar de novo</Text></Pressable>
      </>) : null}
      <Pressable testID="choose-profile-logout" onPress={signOut} style={styles.out}><Text style={styles.outT}>Sair da conta</Text></Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { paddingHorizontal: spacing.md, gap: spacing.sm },
  h: { fontSize: 26, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.base, color: colors.muted, marginBottom: spacing.sm, lineHeight: 24 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 72, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  icon: { width: 48, height: 48, borderRadius: 24, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
  out: { minHeight: 48, alignItems: "center", justifyContent: "center", marginTop: spacing.md },
  outT: { color: colors.brandPrimary, fontWeight: "700", fontSize: fontSize.base },
});
