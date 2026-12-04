import { useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { Logo } from "@/src/components/Logo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const ERRO = "Não foi possível entrar com esses dados. Confira o CPF e o PIN. Se ainda não criou o PIN, toque em “Criar ou redefinir meu PIN”.";

/** Entrar com e-mail + PIN (4 a 6 dígitos). Esqueceu: código de 6 dígitos no e-mail e um PIN novo. */
export default function EntrarPin() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const [modo, setModo] = useState<"entrar" | "pedir" | "confirmar">("entrar");
  const [cpf, setCpf] = useState("");
  const [pin, setPin] = useState("");
  const [codigo, setCodigo] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const so = (v: string, n: number) => v.replace(/\D/g, "").slice(0, n);

  const entrar = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api<any>("/auth/pin/entrar", { method: "POST", body: JSON.stringify({ cpf, pin }) }); await signIn(r.session_token, r.user); }
    catch { setMsg({ ok: false, t: ERRO }); } finally { setBusy(false); }
  };
  const pedir = async () => {
    setBusy(true); setMsg(null);
    await api("/auth/pin/redefinir/pedir", { method: "POST", body: JSON.stringify({ cpf }) }).catch(() => {});
    setBusy(false); setModo("confirmar"); setPin("");
    setMsg({ ok: true, t: "Se houver uma conta com este CPF, enviamos um código de 6 dígitos para o e-mail cadastrado. Ele vale 10 minutos." });
  };
  const confirmar = async () => {
    setBusy(true); setMsg(null);
    try { await api("/auth/pin/redefinir/confirmar", { method: "POST", body: JSON.stringify({ cpf, codigo, pin }) }); setModo("entrar"); setCodigo(""); setMsg({ ok: true, t: "PIN salvo. Agora entre com o seu CPF e o PIN." }); setPin(""); }
    catch { setMsg({ ok: false, t: "Código inválido ou expirado. Peça um novo código." }); } finally { setBusy(false); }
  };
  const okEmail = cpf.replace(/\D/g, "").length === 11;
  const pode = modo === "entrar" ? okEmail && pin.length >= 4 : modo === "pedir" ? okEmail : okEmail && codigo.length === 6 && pin.length >= 4;
  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Logo size={44} horizontal />
        <Text style={s.h1} accessibilityRole="header">{modo === "entrar" ? "Entrar com CPF e PIN" : "Criar ou redefinir o PIN"}</Text>
        <Text style={s.lead}>{modo === "entrar" ? "Use o CPF da sua conta e o PIN de 4 a 6 números." : "Ainda não tem PIN ou esqueceu? Enviamos um código para o e-mail da conta e você escolhe o PIN."}</Text>
        <Text style={s.label}>CPF</Text>
        <TextInput testID="pin-cpf" value={cpf} onChangeText={(v) => { const d = v.replace(/\D/g, "").slice(0, 11); setCpf(d.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2")); }} placeholder="000.000.000-00" placeholderTextColor={colors.muted} keyboardType="number-pad" style={s.input} />
        {modo === "confirmar" ? (<>
          <Text style={s.label}>Código do e-mail</Text>
          <TextInput testID="pin-codigo" value={codigo} onChangeText={(v) => setCodigo(so(v, 6))} keyboardType="number-pad" maxLength={6} textContentType="oneTimeCode" style={s.input} />
        </>) : null}
        {modo !== "pedir" ? (<>
          <Text style={s.label}>{modo === "confirmar" ? "Escolha o PIN (4 a 6 números)" : "PIN"}</Text>
          <TextInput testID="pin-pin" value={pin} onChangeText={(v) => setPin(so(v, 6))} keyboardType="number-pad" secureTextEntry maxLength={6} style={[s.input, s.pin]} onSubmitEditing={modo === "entrar" ? entrar : confirmar} />
        </>) : null}
        <Pressable testID="pin-acao" disabled={!pode || busy} onPress={modo === "entrar" ? entrar : modo === "pedir" ? pedir : confirmar} style={[s.btn, (!pode || busy) && { opacity: 0.5 }]} accessibilityRole="button">
          <Text style={s.btnT}>{busy ? "Aguarde..." : modo === "entrar" ? "Entrar" : modo === "pedir" ? "Enviar código para o e-mail" : "Salvar PIN"}</Text>
        </Pressable>
        {msg ? <Text style={[s.small, { color: msg.ok ? colors.success : colors.error }]} testID="pin-msg">{msg.t}</Text> : null}
        <Pressable testID="pin-trocar-modo" onPress={() => { setMsg(null); setModo(modo === "entrar" ? "pedir" : "entrar"); }} style={s.link}>
          <Text style={s.linkT}>{modo === "entrar" ? "Criar ou redefinir meu PIN" : "Voltar para entrar com PIN"}</Text>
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
