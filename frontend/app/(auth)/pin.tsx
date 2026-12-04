import { useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const ERRO = "Não foi possível entrar com esses dados. Confira o e-mail e o PIN, ou redefina o PIN pelo e-mail.";

/** Entrar com e-mail + PIN (4 a 6 dígitos). Esqueceu: código de 6 dígitos no e-mail e um PIN novo. */
export default function EntrarPin() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const [modo, setModo] = useState<"entrar" | "pedir" | "confirmar">("entrar");
  const [email, setEmail] = useState("");
  const [pin, setPin] = useState("");
  const [codigo, setCodigo] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const so = (v: string, n: number) => v.replace(/\D/g, "").slice(0, n);

  const entrar = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api<any>("/auth/pin/entrar", { method: "POST", body: JSON.stringify({ email, pin }) }); await signIn(r.session_token, r.user); }
    catch { setMsg({ ok: false, t: ERRO }); } finally { setBusy(false); }
  };
  const pedir = async () => {
    setBusy(true); setMsg(null);
    await api("/auth/pin/redefinir/pedir", { method: "POST", body: JSON.stringify({ email }) }).catch(() => {});
    setBusy(false); setModo("confirmar"); setPin("");
    setMsg({ ok: true, t: "Se houver uma conta com este e-mail, enviamos um código de 6 dígitos. Ele vale 10 minutos." });
  };
  const confirmar = async () => {
    setBusy(true); setMsg(null);
    try { await api("/auth/pin/redefinir/confirmar", { method: "POST", body: JSON.stringify({ email, codigo, pin }) }); setModo("entrar"); setCodigo(""); setMsg({ ok: true, t: "PIN redefinido. Entre com o PIN novo." }); setPin(""); }
    catch { setMsg({ ok: false, t: "Código inválido ou expirado. Peça um novo código." }); } finally { setBusy(false); }
  };
  const okEmail = /\S+@\S+\.\S+/.test(email);
  const pode = modo === "entrar" ? okEmail && pin.length >= 4 : modo === "pedir" ? okEmail : okEmail && codigo.length === 6 && pin.length >= 4;
  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Logo size={44} horizontal />
        <Text style={s.h1} accessibilityRole="header">{modo === "entrar" ? "Entrar com PIN" : "Redefinir o PIN"}</Text>
        <Text style={s.lead}>{modo === "entrar" ? "Use o e-mail da sua conta e o PIN de 4 a 6 números que você criou." : "Enviamos um código para o seu e-mail. Depois você escolhe um PIN novo."}</Text>
        <Text style={s.label}>E-mail</Text>
        <TextInput testID="pin-email" value={email} onChangeText={setEmail} placeholder="nome@dominio.com" placeholderTextColor={colors.muted} autoCapitalize="none" autoCorrect={false} keyboardType="email-address" autoComplete="email" style={s.input} />
        {modo === "confirmar" ? (<>
          <Text style={s.label}>Código do e-mail</Text>
          <TextInput testID="pin-codigo" value={codigo} onChangeText={(v) => setCodigo(so(v, 6))} keyboardType="number-pad" maxLength={6} textContentType="oneTimeCode" style={s.input} />
        </>) : null}
        {modo !== "pedir" ? (<>
          <Text style={s.label}>{modo === "confirmar" ? "PIN novo" : "PIN"}</Text>
          <TextInput testID="pin-pin" value={pin} onChangeText={(v) => setPin(so(v, 6))} keyboardType="number-pad" secureTextEntry maxLength={6} style={[s.input, s.pin]} onSubmitEditing={modo === "entrar" ? entrar : confirmar} />
        </>) : null}
        <Pressable testID="pin-acao" disabled={!pode || busy} onPress={modo === "entrar" ? entrar : modo === "pedir" ? pedir : confirmar} style={[s.btn, (!pode || busy) && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btnT}>{busy ? "Aguarde..." : modo === "entrar" ? "Entrar" : modo === "pedir" ? "Enviar código para o e-mail" : "Salvar PIN novo"}</Text>
        </Pressable>
        {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID="pin-msg">{msg.t}</Text> : null}
        <Pressable testID="pin-trocar-modo" onPress={() => { setMsg(null); setModo(modo === "entrar" ? "pedir" : "entrar"); }} style={s.link}>
          <Text style={s.linkT}>{modo === "entrar" ? "Esqueci meu PIN" : "Voltar para entrar com PIN"}</Text>
        </Pressable>
        <Pressable testID="pin-voltar" onPress={() => router.replace("/(auth)/acesso" as any)} style={s.link}><Text style={s.linkT}>Outras formas de entrar</Text></Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { flexGrow: 1, gap: spacing.md, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 520, alignSelf: "center" },
  h1: { fontSize: 30, lineHeight: 38, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, marginBottom: -spacing.xs },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  pin: { fontSize: 28, letterSpacing: 10, textAlign: "center" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
});
