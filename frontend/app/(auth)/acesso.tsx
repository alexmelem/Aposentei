import { useCallback, useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter, useLocalSearchParams } from "expo-router";
import { Logo } from "@/src/components/Logo";
import { PrivacyLink } from "@/src/components/AiNotice";
import { SocialLogin } from "@/src/components/SocialLogin";
import { AcessoErro } from "@/src/components/acesso/AcessoErro";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { acessoPost, dispositivo, Estado } from "@/src/utils/acesso";

/** Tela 1 do acesso sem senha: um campo (e-mail). A resposta é a mesma para quem tem e quem não tem conta. */
export default function Acesso() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const p = useLocalSearchParams<{ contato?: string }>();
  const [contato, setContato] = useState(p.contato || "");
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState<{ estado: Estado; info: any } | null>(null);
  const [outras, setOutras] = useState(false);
  const [socialErr, setSocialErr] = useState<string | null>(null);
  const onSocialError = useCallback((m: string | null) => setSocialErr(m), []);

  const enviar = async () => {
    if (busy) return;
    setBusy(true);
    const r = await acessoPost("/auth/codigo/solicitar", { contato, dispositivo: await dispositivo() });
    setBusy(false);
    if (r.data.estado === "codigo_enviado") {
      router.push({ pathname: "/(auth)/codigo", params: { contato, destino: r.data.destino } } as any);
      return;
    }
    setErro({ estado: (r.data.estado as Estado) || "falha_no_envio", info: r.data });
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Logo size={44} horizontal />
        {erro ? (
          <AcessoErro estado={erro.estado} info={erro.info}
            onPrimaria={() => (erro.estado === "falha_no_envio" ? (setErro(null), enviar()) : setErro(null))}
            onSecundaria={() => (erro.estado === "falha_no_envio" ? (setErro(null), setContato("")) : router.push("/(auth)/ajuda" as any))} />
        ) : (<>
          <View style={{ gap: spacing.sm }}>
            <Text style={s.h1} accessibilityRole="header">Entrar ou criar conta</Text>
            <Text style={s.lead}>Digite seu e-mail. Enviamos um código de 6 dígitos, sem senha. Se já criou um PIN, entre com ele.</Text>
          </View>
          <View style={{ gap: spacing.xs }}>
            <Text style={s.label} nativeID="acesso-contato-label">E-mail</Text>
            <TextInput testID="acesso-contato" value={contato} onChangeText={setContato} placeholder="nome@dominio.com"
              placeholderTextColor={colors.muted} autoCapitalize="none" autoCorrect={false} autoComplete="email" textContentType="username" inputMode="email"
              accessibilityLabelledBy="acesso-contato-label" returnKeyType="send" onSubmitEditing={enviar} style={s.input} />
          </View>
          <Pressable testID="acesso-enviar" onPress={enviar} disabled={busy || !contato.trim()} accessibilityRole="button" accessibilityState={{ disabled: busy || !contato.trim(), busy }}
            style={({ pressed }) => [s.btn, (busy || !contato.trim()) && { opacity: 0.5 }, pressed && { opacity: 0.85 }]}>
            <Text style={s.btnT}>{busy ? "Enviando..." : "Receber código"}</Text>
          </Pressable>
          <Pressable testID="acesso-pin" onPress={() => router.push("/(auth)/pin" as any)} accessibilityRole="button" style={s.ghost}>
            <Text style={s.ghostT}>Entrar com CPF e PIN</Text>
          </Pressable>
          <Text style={s.small}>Ao continuar, você aceita:</Text>
          <PrivacyLink />

          <Pressable testID="acesso-outras" onPress={() => setOutras(!outras)} accessibilityRole="button" accessibilityState={{ expanded: outras }} style={s.link}>
            <Text style={s.linkT}>{outras ? "Ocultar outras formas de entrar" : "Outras formas de entrar"}</Text>
          </Pressable>
          {outras ? (
            <View style={{ gap: spacing.sm }}>
              <SocialLogin onError={onSocialError} />
              {socialErr ? <Text style={[s.small, { color: colors.error }]}>{socialErr}</Text> : null}
              <Pressable testID="acesso-senha" onPress={() => router.push("/(auth)/login")} accessibilityRole="button" style={s.ghost}>
                <Text style={s.ghostT}>Entrar com e-mail e senha</Text>
              </Pressable>
            </View>
          ) : null}
        </>)}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { flexGrow: 1, gap: spacing.lg, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 520, alignSelf: "center" },
  h1: { fontSize: 32, lineHeight: 40, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
  ghost: { minHeight: 56, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurface, alignItems: "center", justifyContent: "center" },
  ghostT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
});
