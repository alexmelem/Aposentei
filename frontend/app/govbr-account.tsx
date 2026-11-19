import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { HelpButton } from "@/src/components/HelpButton";
import { LegalOfferBubble } from "@/src/components/LegalOfferBubble";
import { PasswordInput } from "@/src/components/PasswordInput";
import { GovConsent } from "@/src/components/GovConsent";
import { GovWarning } from "@/src/components/GovWarning";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const TWO_FA_MSG = "Se a sua conta gov.br tiver verificação em duas etapas, nossa equipe vai entrar em contato com você para pedir o código que chega no seu celular. Nunca passe esse código para outras pessoas.";

export default function GovAccount() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [has2fa, setHas2fa] = useState<boolean | null>(null);
  const [consent, setConsent] = useState(false);
  const [saved, setSaved] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [accepted, setAccepted] = useState(false);

  const remove = async () => {
    setBusy(true); setError(null);
    try { await api("/gov-credentials", { method: "DELETE" }); setSaved(null); setLogin(""); setPassword(""); setHas2fa(null); setConsent(false); setConfirmDel(false); setDeleted(true); }
    catch { setError("Não foi possível excluir. Tente de novo."); } finally { setBusy(false); }
  };

  const [loaded, setLoaded] = useState(false);
  useEffect(() => { api("/gov-credentials").then((c: any) => { if (c.saved) { setSaved(c); setLogin(c.login || ""); setHas2fa(c.has_2fa); } }).catch(() => {}).finally(() => setLoaded(true)); }, []);

  const save = async () => {
    if (!login.trim() || !password) return setError("Digite o CPF e a senha do gov.br.");
    if (has2fa === null) return setError("Responda se tem verificação em duas etapas.");
    if (!consent) return setError("Marque que você concorda com a guarda e o uso dos seus dados.");
    setError(null); setBusy(true);
    try { await api("/gov-credentials", { method: "POST", body: JSON.stringify({ login: login.trim(), password, has_2fa: has2fa, consent }) }); setDone(true); setPassword(""); }
    catch { setError("Não foi possível salvar. Tente de novo."); } finally { setBusy(false); }
  };

  if (done) {
    const text = `Pronto, guardamos seu acesso com segurança. ${has2fa ? TWO_FA_MSG + " " : ""}Nossa equipe dará um retorno em até 2 dias úteis.`;
    return (
      <View style={styles.root}>
        <ScreenHeader title="Conta gov.br" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
          <View style={styles.doneBox} testID="gov-done">
            <MaterialCommunityIcons name="shield-check" size={64} color={colors.success} />
            <Text style={styles.doneText}>{text}</Text>
            <ListenButton text={text} autoPlay testID="gov-done-listen" />
          </View>
          <PrimaryButton testID="gov-go-home" title="Voltar ao início" onPress={() => router.dismissTo("/(tabs)")} />
        </ScrollView>
      </View>
    );
  }

  if (!loaded) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Minha conta gov.br" />
        <ActivityIndicator style={{ marginTop: spacing.xl }} color={colors.brandPrimary} testID="gov-loading" />
      </View>
    );
  }

  if (!saved && !accepted) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Minha conta gov.br" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + 140 }} testID="gov-gate">
          <GovWarning />
          <GovConsent testID="gov-gate-consent" value={consent} onChange={(v) => { setConsent(v); setError(null); }} />
          {error ? <Text style={styles.err} testID="gov-gate-error">{error}</Text> : null}
          <PrimaryButton testID="gov-gate-accept" title="Concordo e quero informar" onPress={() => (consent ? setAccepted(true) : setError("Para continuar, marque que você concorda."))}
            icon={<MaterialCommunityIcons name="shield-check" size={24} color={colors.onBrandPrimary} />} />
          <PrimaryButton testID="gov-gate-skip" title="Não quero informar agora" variant="outline" onPress={() => (router.canGoBack() ? router.back() : router.dismissTo("/(tabs)"))} />
          <PrimaryButton testID="gov-gate-diy" title="Ver o passo a passo para fazer sozinho" variant="outline" onPress={() => router.push("/govbr")} />
        </ScrollView>
        <LegalOfferBubble />
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <ScreenHeader title="Minha conta gov.br" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + 140 }} keyboardShouldPersistTaps="handled">
          <View style={styles.info}>
            <MaterialCommunityIcons name="lock" size={32} color={colors.onBrandPrimary} />
            <Text style={styles.infoText}>Opcional: se você quiser, a nossa equipe faz o pedido no Meu INSS por você. Para isso, precisa do acesso da sua conta gov.br. Ele fica guardado de forma protegida (criptografado) e só a equipe vê.</Text>
          </View>
          {saved ? <Text style={styles.saved} testID="gov-saved">Acesso já cadastrado ({saved.login}). Você pode atualizar abaixo.</Text> : null}
          <Text style={styles.label}>CPF (login do gov.br)</Text>
          <TextInput testID="gov-login" style={styles.input} value={login} onChangeText={(v) => { setLogin(v); setError(null); }} keyboardType="number-pad" placeholder="000.000.000-00" placeholderTextColor={colors.muted} />
          <Text style={styles.label}>Senha do gov.br</Text>
          <PasswordInput testID="gov-password" style={styles.input} value={password} onChangeText={(v) => { setPassword(v); setError(null); }} placeholder="Sua senha" placeholderTextColor={colors.muted} />
          <Text style={styles.label}>Sua conta pede um código no celular para entrar? (verificação em duas etapas)</Text>
          <View style={styles.row}>
            {[{ v: true, l: "Sim" }, { v: false, l: "Não" }].map((o) => (
              <Pressable key={o.l} testID={`gov-2fa-${o.v ? "yes" : "no"}`} onPress={() => { setHas2fa(o.v); setError(null); }} style={[styles.opt, has2fa === o.v && styles.optOn]}>
                <Text style={[styles.optText, has2fa === o.v && { color: colors.onBrandPrimary }]}>{o.l}</Text>
              </Pressable>
            ))}
          </View>
          {has2fa ? <View style={styles.warn} testID="gov-2fa-info"><MaterialCommunityIcons name="cellphone-message" size={28} color={colors.warning} /><Text style={styles.warnText}>{TWO_FA_MSG}</Text></View> : null}
          <GovConsent testID="gov-consent" value={consent} onChange={(v) => { setConsent(v); setError(null); }} />
          {error ? <Text style={styles.err} testID="gov-error">{error}</Text> : null}
          <PrimaryButton testID="gov-save" title="Guardar com segurança" onPress={save} loading={busy} icon={<MaterialCommunityIcons name="shield-lock" size={24} color={colors.onBrandPrimary} />} />
          {saved ? (
            !confirmDel ? (
              <PrimaryButton testID="gov-delete" title="Excluir meu login do Meu INSS" variant="outline" onPress={() => setConfirmDel(true)}
                icon={<MaterialCommunityIcons name="delete" size={24} color={colors.error} />} />
            ) : (
              <View style={styles.warn} testID="gov-delete-box">
                <Text style={styles.warnText}>Apagar seu login e senha do app? A equipe não poderá mais fazer pedidos por você até você cadastrar de novo.</Text>
                <PrimaryButton testID="gov-delete-confirm" title="Sim, excluir" onPress={remove} loading={busy} />
                <PrimaryButton testID="gov-delete-cancel" title="Cancelar" variant="outline" onPress={() => setConfirmDel(false)} />
              </View>
            )
          ) : null}
          {deleted ? <Text style={styles.saved} testID="gov-deleted">Seu login do Meu INSS foi excluído do app.</Text> : null}
          <HelpButton step="Cadastrar conta gov.br" testID="gov-help" />
        </ScrollView>
      </KeyboardAvoidingView>
      <LegalOfferBubble />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  info: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  infoText: { flex: 1, color: colors.onBrandPrimary, fontSize: fontSize.base, lineHeight: 26, fontWeight: "600" },
  saved: { fontSize: fontSize.base, color: colors.success, fontWeight: "700" },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 60, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", gap: spacing.md },
  opt: { flex: 1, minHeight: 64, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  optOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  optText: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  warnText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 64 },
  checkText: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
  doneBox: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  doneText: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 32, textAlign: "center" },
});
