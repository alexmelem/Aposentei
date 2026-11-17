import { useCallback, useState } from "react";
import { ActivityIndicator, ScrollView, Share, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Indicação Premiada: quem indica e o amigo ganham desconto quando o amigo contrata um plano. */
export default function Referral() {
  const insets = useSafeAreaInsets();
  const [r, setR] = useState<any>(null);
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => { api<any>("/referral").then(setR).catch(() => setMsg({ ok: false, text: "Não foi possível carregar agora." })); }, []);
  useFocusEffect(load);

  const share = () => Share.share({ message: `Use o meu código ${r.code} no INSS Fácil e ganhe ${money(r.bonus)} de desconto para pedir seu benefício no INSS: ${r.link}` }).catch(() => {});

  const apply = async () => {
    if (!code.trim()) return setMsg({ ok: false, text: "Digite o código de quem indicou você." });
    setBusy(true); setMsg(null);
    try { await api("/referral/apply", { method: "POST", body: JSON.stringify({ code }) }); setMsg({ ok: true, text: "Código aplicado! Você ganha o desconto quando contratar um plano." }); setCode(""); load(); }
    catch (e: any) { setMsg({ ok: false, text: ({ codigo_invalido: "Código não encontrado.", codigo_proprio: "Esse é o seu próprio código.", indicacao_circular: "Esse amigo foi indicado por você.", ja_contratou: "O código só vale antes de contratar um plano.", ja_indicado: "Você já usou um código." } as any)[e.message] || "Não foi possível aplicar." }); }
    finally { setBusy(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Indique e ganhe" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {!r ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : (
            <>
              <View style={styles.hero} testID="referral-hero">
                <MaterialCommunityIcons name="gift" size={48} color={colors.brandPrimary} />
                <Text style={styles.big}>Ganhe {money(r.bonus)} por amigo</Text>
                <Text style={styles.t}>Quando um amigo contratar um plano com o seu código, você e ele ganham {money(r.bonus)} de desconto nas parcelas.</Text>
              </View>
              <View style={styles.card}>
                <Text style={styles.label}>Seu código</Text>
                <Text style={styles.code} testID="referral-code" selectable>{r.code}</Text>
                <PrimaryButton testID="referral-share" title="Compartilhar com amigos" onPress={share}
                  icon={<MaterialCommunityIcons name="share-variant" size={24} color={colors.onBrandPrimary} />} />
              </View>
              <View style={styles.card} testID="referral-credit">
                <Text style={styles.label}>Seu desconto acumulado</Text>
                <Text style={styles.credit}>{money(r.credit)}</Text>
                <Text style={styles.t}>É abatido automaticamente das próximas parcelas do seu plano.</Text>
                {r.friends.length ? r.friends.map((f: any, i: number) => (
                  <Text key={i} style={styles.t}>✔ {f.name} contratou — +{money(f.bonus)}</Text>
                )) : <Text style={styles.muted}>Nenhum amigo contratou ainda.</Text>}
              </View>
              {r.can_apply ? (
                <View style={styles.card} testID="referral-apply-box">
                  <Text style={styles.label}>Foi indicado por alguém?</Text>
                  <TextInput testID="referral-apply-code" style={styles.input} value={code} onChangeText={(v) => setCode(v.toUpperCase())} autoCapitalize="characters" placeholder="Código de quem indicou" placeholderTextColor={colors.muted} />
                  <PrimaryButton testID="referral-apply" title="Usar código" variant="outline" loading={busy} onPress={apply} />
                </View>
              ) : r.referred ? <Text style={styles.muted} testID="referral-referred">Você foi indicado por um amigo. O desconto entra quando você contrata um plano.</Text> : null}
            </>
          )}
          {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="referral-msg">{msg.text}</Text> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  hero: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  big: { fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface, textAlign: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  code: { fontSize: 36, fontWeight: "900", letterSpacing: 6, color: colors.brandPrimary, textAlign: "center" },
  credit: { fontSize: fontSize.xl, fontWeight: "900", color: colors.success },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26, textAlign: "left" },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  msg: { fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
});
