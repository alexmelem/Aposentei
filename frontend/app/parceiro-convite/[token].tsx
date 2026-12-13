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

/** Convite ao dono do código: cria a conta (ou entra) com o e-mail do convite e já abre o relatório de parceiro. */
export default function ParceiroConvite() {
  const { token } = useLocalSearchParams<{ token: string }>();
  const { user, signOut } = useAuth() as any;
  const [outra, setOutra] = useState(false);
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [c, setC] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api(`/parceiro/convite/${token}`).then(setC).catch((e) => setErr(msgErro(e, "Este convite não vale mais."))); }, [token]);
  const aceitar = async () => {
    if (!user) {  // depois de criar a conta ou entrar, volta para este convite
      await AsyncStorage.setItem("apos_login", `/parceiro-convite/${token}`);
      router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any);
      return;
    }
    setBusy(true); setErr("");
    try {
      await api(`/parceiro/convite/${token}/aceitar`, { method: "POST" });
      router.replace("/parceiro" as any);
    } catch (e: any) { setErr(msgErro(e, "Não foi possível ligar o código agora. Tente de novo.")); setOutra(String(e?.message || "").includes("PA-02")); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title="Convite de parceiro" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        {!c && !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
        {c ? (
          <View style={s.card} testID="parceiro-convite-card">
            <MaterialCommunityIcons name="handshake-outline" size={40} color={colors.brandPrimary} />
            <Text style={s.t}>{c.nome ? `${c.nome}, o` : "O"} código {c.code} é seu</Text>
            <Text style={s.p}>{c.rateio_pct ? `Você recebe ${String(c.rateio_pct).replace(".", ",")}% de cada pagamento dos clientes que usarem o código, direto na sua carteira.` : "Acompanhe os clientes que usarem o seu código."}</Text>
            <Text style={s.small}>Use a conta do e-mail {c.email}. {user ? "" : "Se ainda não tem conta, crie agora e escreva esse e-mail no cadastro (ou deixe o e-mail em branco: ele é preenchido pelo convite)."}</Text>
            <Pressable onPress={aceitar} disabled={busy} style={s.cta} accessibilityRole="button" testID="parceiro-convite-aceitar">
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.ctaT}>{user ? "Ver o meu relatório" : "Criar conta ou entrar"}</Text>}
            </Pressable>
          </View>
        ) : null}
        {err ? <Text style={s.err} testID="parceiro-convite-erro">{err}</Text> : null}
        {outra ? (
          <Pressable onPress={async () => { await signOut(); setOutra(false); setErr(""); }} style={s.out} accessibilityRole="button" testID="parceiro-convite-trocar">
            <Text style={s.outT}>Sair e entrar com o e-mail do convite</Text>
          </Pressable>
        ) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  small: { fontSize: 15, lineHeight: 21, color: colors.muted },
  err: { fontSize: fontSize.base, color: colors.error },
  cta: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.xs },
  out: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  outT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  ctaT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
