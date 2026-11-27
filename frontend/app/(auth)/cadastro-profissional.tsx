import { useState } from "react";
import { Linking, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const FIELDS: { k: string; label: string; ph?: string; kb?: any }[] = [
  { k: "name", label: "Nome completo" }, { k: "email", label: "E-mail", kb: "email-address" }, { k: "phone", label: "Celular com DDD", kb: "phone-pad" },
  { k: "registro", label: "Número da OAB / CRM" }, { k: "uf", label: "UF do registro", ph: "PA" }, { k: "specialty", label: "Especialidade (opcional)" },
  { k: "city", label: "Cidade (opcional)" }, { k: "bio", label: "Apresentação curta (opcional)" },
];

/** Cadastro do advogado ou médico: entra na hora; aparece no diretório e no mural só depois da aprovação da equipe. */
export default function ProSignup() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const [kind, setKind] = useState<"lawyer" | "doctor">("lawyer");
  const [f, setF] = useState<Record<string, string>>({});
  const [pw, setPw] = useState("");
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const submit = async () => {
    if (!agree) return setErr("Marque o aceite do termo para continuar.");
    if (!f.name || !f.email || !f.phone || !f.registro || (f.uf || "").length !== 2 || pw.length < 8) return setErr("Preencha nome, e-mail, celular, registro, UF (2 letras) e senha com 8 ou mais caracteres.");
    setBusy(true); setErr(null);
    try {
      const r = await api<any>("/auth/signup-pro", { method: "POST", body: JSON.stringify({ ...f, kind, password: pw, uf: f.uf.toUpperCase(), accept_terms: true }) });
      await signIn(r.session_token, r.user);
      router.replace(kind === "lawyer" ? "/lawyer" : "/doctor");
    } catch (e: any) {
      const m = String(e?.message || "");
      setErr(m.includes("email_already") ? "Este e-mail já tem conta." : m.includes("telefone") ? "Celular inválido." : "Não foi possível cadastrar. Confira os dados.");
    } finally { setBusy(false); }
  };
  return (
    <View style={styles.root}>
      <ScreenHeader title="Cadastro de profissional" />
      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: insets.bottom + spacing.xl }} testID="pro-signup-screen" keyboardShouldPersistTaps="handled">
        <Text style={styles.lead}>Advogados e médicos usam o Aposentei! como ferramenta: diretório, mural de pedidos, chat, agenda e recebimento direto do cliente pelo app. Sem percentual sobre o seu trabalho.</Text>
        <View style={styles.row}>
          {(["lawyer", "doctor"] as const).map((k) => (
            <Pressable key={k} testID={`pro-signup-kind-${k}`} onPress={() => setKind(k)} style={[styles.seg, kind === k && styles.segOn]} accessibilityRole="radio" accessibilityState={{ checked: kind === k }}>
              <Text style={[styles.segT, kind === k && { color: colors.onBrandPrimary }]}>{k === "lawyer" ? "Sou advogado(a)" : "Sou médico(a)"}</Text>
            </Pressable>
          ))}
        </View>
        {FIELDS.map((x) => (
          <View key={x.k} style={{ gap: 4 }}>
            <Text style={styles.label}>{x.k === "registro" ? (kind === "lawyer" ? "Número da OAB" : "Número do CRM") : x.label}</Text>
            <TextInput testID={`pro-signup-${x.k}`} value={f[x.k] || ""} onChangeText={(v) => setF({ ...f, [x.k]: v })} keyboardType={x.kb} autoCapitalize={x.k === "email" ? "none" : x.k === "uf" ? "characters" : "sentences"}
              maxLength={x.k === "uf" ? 2 : x.k === "bio" ? 600 : 120} multiline={x.k === "bio"} placeholder={x.ph} placeholderTextColor={colors.muted} style={[styles.input, x.k === "bio" && { minHeight: 90 }]} />
          </View>
        ))}
        <Text style={styles.label}>Senha (8 ou mais caracteres)</Text>
        <PasswordInput testID="pro-signup-password" value={pw} onChangeText={setPw} style={styles.input} />
        <Pressable testID="pro-signup-agree" onPress={() => setAgree(!agree)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
          <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={30} color={colors.brandPrimary} />
          <Text style={[styles.small, { flex: 1 }]}>Li e aceito o Termo de Uso da Plataforma para {kind === "lawyer" ? "advogados" : "médicos"}, com contratação eletrônica (data, hora e IP registrados), que vale como título executivo extrajudicial.</Text>
        </Pressable>
        <Pressable testID="pro-signup-terms" onPress={() => Linking.openURL(`${API_URL}/api/termo-profissional?kind=${kind}`)}><Text style={styles.link}>Ler o termo completo</Text></Pressable>
        <Text style={styles.small}>Você entra na hora. O seu nome só aparece no diretório e no mural depois que a equipe conferir o seu registro.</Text>
        {err ? <Text style={styles.err} testID="pro-signup-error">{err}</Text> : null}
        <PrimaryButton testID="pro-signup-submit" title="Criar meu cadastro" loading={busy} onPress={submit} />
      </KeyboardAwareScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  row: { flexDirection: "row", gap: spacing.sm },
  seg: { flex: 1, minHeight: 52, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  label: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 52, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 56 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  link: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, minHeight: 44, textAlignVertical: "center" },
  err: { color: colors.error, fontSize: fontSize.sm, fontWeight: "700" },
});
