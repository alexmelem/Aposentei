import { useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { acessoPost, dispositivo } from "@/src/utils/acesso";

/** "Falar com o suporte" antes de entrar: um contato e uma mensagem; a equipe responde no contato informado. */
export default function Ajuda() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [contato, setContato] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<{ ok: boolean; t: string } | null>(null);

  const enviar = async () => {
    setBusy(true);
    const r = await acessoPost("/auth/ajuda", { contato, mensagem: msg, dispositivo: await dispositivo() });
    setBusy(false);
    setRes(r.status === 200 ? { ok: true, t: "Recebemos sua mensagem. A equipe responde no contato informado." }
      : r.data.estado === "contato_invalido" ? { ok: false, t: "Digite um e-mail completo, como nome@dominio.com, ou um celular com DDD." }
        : { ok: false, t: "Não conseguimos enviar agora. Tente de novo em alguns instantes." });
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.md, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Pressable testID="header-back" onPress={() => (router.canGoBack() ? router.back() : router.replace("/(auth)/acesso" as any))} accessibilityRole="button" accessibilityLabel="Voltar" hitSlop={10} style={s.back}>
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
        </Pressable>
        <Text style={s.h1} accessibilityRole="header">Falar com o suporte</Text>
        <Text style={s.lead}>Conte o que aconteceu. Não precisa entrar na conta.</Text>
        <View style={{ gap: spacing.xs }}>
          <Text style={s.label}>Seu e-mail ou WhatsApp</Text>
          <TextInput testID="ajuda-contato" value={contato} onChangeText={setContato} autoCapitalize="none" autoCorrect={false} placeholder="nome@dominio.com ou (11) 99999-9999" placeholderTextColor={colors.muted} style={s.input} />
        </View>
        <View style={{ gap: spacing.xs }}>
          <Text style={s.label}>Mensagem</Text>
          <TextInput testID="ajuda-mensagem" value={msg} onChangeText={setMsg} multiline maxLength={1000} placeholder="Ex.: o código não chega no meu e-mail" placeholderTextColor={colors.muted} style={[s.input, { minHeight: 120, paddingTop: spacing.sm, textAlignVertical: "top" }]} />
        </View>
        {res ? <Text testID="ajuda-res" style={[s.lead, { color: res.ok ? colors.success : colors.error }]}>{res.t}</Text> : null}
        <Pressable testID="ajuda-enviar" onPress={enviar} disabled={busy || !contato.trim() || msg.trim().length < 5 || !!res?.ok} accessibilityRole="button"
          style={({ pressed }) => [s.btn, (busy || !contato.trim() || msg.trim().length < 5 || !!res?.ok) && { opacity: 0.5 }, pressed && { opacity: 0.85 }]}>
          <Text style={s.btnT}>{busy ? "Enviando..." : "Enviar mensagem"}</Text>
        </Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { flexGrow: 1, gap: spacing.md, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 520, alignSelf: "center" },
  back: { minWidth: 44, minHeight: 44, justifyContent: "center" },
  h1: { fontSize: 32, lineHeight: 40, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
