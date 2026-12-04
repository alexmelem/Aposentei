import { useEffect, useRef, useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { AcessoErro } from "@/src/components/acesso/AcessoErro";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { acessoPost, dispositivo, nomeDispositivo, Estado } from "@/src/utils/acesso";

/** Tela 2 do acesso sem senha: código de 6 dígitos (preenchimento automático do aparelho), confirmação ao completar. */
export default function Codigo() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const { contato = "", destino: destino0 = "" } = useLocalSearchParams<{ contato: string; destino: string }>();
  const [destino, setDestino] = useState(destino0);
  const [codigo, setCodigo] = useState("");
  const [busy, setBusy] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [erro, setErro] = useState<{ estado: Estado; info: any } | null>(null);
  const ref = useRef<any>(null);

  const confirmar = async (c: string) => {
    if (busy || c.length !== 6) return;
    setBusy(true); setAviso(null);
    const r = await acessoPost("/auth/codigo/confirmar", { contato, codigo: c, dispositivo: await dispositivo(), nome_dispositivo: nomeDispositivo() });
    setBusy(false);
    if (r.status === 200 && r.data.session_token) { await signIn(r.data.session_token, r.data.user); return; }
    setCodigo("");
    setErro({ estado: (r.data.estado as Estado) || "falha_no_envio", info: r.data });
  };
  useEffect(() => { if (codigo.length === 6) confirmar(codigo); }, [codigo]); // eslint-disable-line react-hooks/exhaustive-deps

  const reenviar = async () => {
    setBusy(true); setErro(null); setAviso(null);
    const r = await acessoPost("/auth/codigo/solicitar", { contato, dispositivo: await dispositivo() });
    setBusy(false);
    if (r.data.estado === "codigo_enviado") { setDestino(r.data.destino); setAviso("Enviamos um novo código. O anterior deixou de valer."); setTimeout(() => ref.current?.focus(), 50); }
    else setErro({ estado: (r.data.estado as Estado) || "falha_no_envio", info: r.data });
  };
  const trocar = () => router.replace({ pathname: "/(auth)/acesso", params: {} } as any);
  const ajuda = () => router.push("/(auth)/ajuda" as any);

  const acoes: Record<Estado, [() => void, (() => void)?]> = {
    codigo_incorreto: [() => { setErro(null); setTimeout(() => ref.current?.focus(), 50); }, reenviar],
    codigo_expirado: [reenviar, trocar],
    tentativas_excessivas: [trocar, ajuda],
    reenvio_bloqueado: [() => setErro(null), ajuda],
    falha_no_envio: [reenviar, trocar],
    contato_invalido: [trocar],
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.root}>
      <ScrollView contentContainerStyle={[s.scroll, { paddingTop: insets.top + spacing.md, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Pressable testID="header-back" onPress={trocar} accessibilityRole="button" accessibilityLabel="Voltar" hitSlop={10} style={s.back}>
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
        </Pressable>
        {erro ? (
          <AcessoErro estado={erro.estado} info={{ ...erro.info, destino: erro.info.destino || destino }} onPrimaria={acoes[erro.estado][0]} onSecundaria={acoes[erro.estado][1]} />
        ) : (<>
          <View style={{ gap: spacing.sm }}>
            <Text style={s.h1} accessibilityRole="header">Digite o código</Text>
            <Text style={s.lead} testID="codigo-destino">Enviamos 6 dígitos para {destino}. O código vale 10 minutos.</Text>
          </View>
          <Pressable onPress={() => ref.current?.focus()} accessibilityRole="none" style={s.boxes}>
            {Array.from({ length: 6 }).map((_, i) => (
              <View key={i} style={[s.box, codigo.length === i && s.boxOn]}><Text style={s.dig}>{codigo[i] || ""}</Text></View>
            ))}
            <TextInput ref={ref} testID="codigo-input" value={codigo} onChangeText={(v) => setCodigo(v.replace(/\D/g, "").slice(0, 6))} autoFocus
              keyboardType="number-pad" inputMode="numeric" maxLength={6} textContentType="oneTimeCode" autoComplete={Platform.OS === "android" ? "sms-otp" : "one-time-code"}
              accessibilityLabel="Código de 6 dígitos" style={s.hidden} caretHidden />
          </Pressable>
          {aviso ? <Text style={s.ok} testID="codigo-aviso">{aviso}</Text> : null}
          <Pressable testID="codigo-confirmar" onPress={() => confirmar(codigo)} disabled={busy || codigo.length !== 6} accessibilityRole="button"
            style={({ pressed }) => [s.btn, (busy || codigo.length !== 6) && { opacity: 0.5 }, pressed && { opacity: 0.85 }]}>
            <Text style={s.btnT}>{busy ? "Conferindo..." : "Entrar"}</Text>
          </Pressable>
          <Pressable testID="codigo-reenviar" onPress={reenviar} disabled={busy} accessibilityRole="button" style={s.link}><Text style={s.linkT}>Receber um novo código</Text></Pressable>
          <Pressable testID="codigo-trocar" onPress={trocar} accessibilityRole="button" style={s.link}><Text style={s.linkT}>Trocar o e-mail ou WhatsApp</Text></Pressable>
        </>)}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { flexGrow: 1, gap: spacing.lg, paddingHorizontal: spacing.lg, width: "100%", maxWidth: 520, alignSelf: "center" },
  back: { minWidth: 44, minHeight: 44, justifyContent: "center" },
  h1: { fontSize: 32, lineHeight: 40, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, lineHeight: 26, color: colors.muted },
  boxes: { flexDirection: "row", gap: spacing.xs, justifyContent: "space-between" },
  box: { flex: 1, maxWidth: 60, aspectRatio: 0.85, minHeight: 56, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceSecondary },
  boxOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  dig: { fontSize: 28, fontWeight: "800", color: colors.onSurface },
  hidden: { position: "absolute", opacity: 0, width: "100%", height: "100%" },
  ok: { fontSize: fontSize.sm, color: colors.success, fontWeight: "600" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
});
