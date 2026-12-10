import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, Share, StyleSheet, Text, TextInput, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { COMPRA_NO_APP } from "@/src/utils/compras";
import { SemCompraIos } from "@/src/components/SemCompraIos";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Indicação Premiada da Conferência do CNIS/PPP: o amigo ganha desconto na 1ª compra de créditos e quem indicou ganha 1 crédito. */
function ReferralTela() {
  const insets = useSafeAreaInsets();
  const [r, setR] = useState<any>(null);
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const load = useCallback(() => { api<any>("/referral").then(setR).catch(() => setMsg({ ok: false, text: "Não foi possível carregar agora." })); }, []);
  useFocusEffect(load);

  const shareText = () => `Use o meu código ${r.code} no Aposentei! e ganhe ${r.pct}% de desconto na Conferência do seu CNIS/PPP por IA: ${r.link}`;
  const share = () => Share.share({ message: shareText() }).catch(() => copyLink());
  const sendWhatsApp = () => Linking.openURL(`https://wa.me/?text=${encodeURIComponent(shareText())}`).catch(() => share());
  const copyLink = async () => {
    try {
      if ((await Clipboard.setStringAsync(r.link)) === false) throw new Error("copy");
      setCopied(true); setTimeout(() => setCopied(false), 2500);
    }
    catch { setMsg({ ok: false, text: "Não foi possível copiar. Toque e segure o link acima para copiar." }); }
  };

  const apply = async () => {
    if (!code.trim()) return setMsg({ ok: false, text: "Digite o código de quem indicou você." });
    setBusy(true); setMsg(null);
    try { await api("/referral/apply", { method: "POST", body: JSON.stringify({ code }) }); setMsg({ ok: true, text: "Código aplicado! O desconto entra na sua 1ª compra de créditos da Conferência." }); setCode(""); load(); }
    catch (e: any) { setMsg({ ok: false, text: ({ codigo_invalido: "Código não encontrado.", codigo_proprio: "Esse é o seu próprio código.", indicacao_circular: "Esse amigo foi indicado por você.", ja_contratou: "O código só vale antes da 1ª compra de créditos.", ja_indicado: "Você já usou um código." } as any)[e.message] || "Não foi possível aplicar." }); }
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
                <Text style={styles.big}>Ganhe 1 conferência por amigo</Text>
                <Text style={styles.t}>Seu amigo ganha {r.pct}% de desconto em 1 crédito na 1ª compra da Conferência do CNIS/PPP por IA ({money(r.price * (1 - r.pct / 100))} em vez de {money(r.price)}). Quando ele pagar, você ganha 1 crédito.</Text>
              </View>
              <View style={styles.card}>
                <Text style={styles.label}>Seu código</Text>
                <Text style={styles.code} testID="referral-code" selectable>{r.code}</Text>
                <Pressable testID="referral-whatsapp" onPress={sendWhatsApp} style={styles.wa} accessibilityRole="button">
                  <MaterialCommunityIcons name="whatsapp" size={28} color="#FFFFFF" />
                  <Text style={styles.waText}>Enviar pelo WhatsApp</Text>
                </Pressable>
                <Text style={styles.label}>Seu link</Text>
                <Text style={styles.link} testID="referral-link" selectable>{r.link}</Text>
                <PrimaryButton testID="referral-copy" title={copied ? "Link copiado!" : "Copiar link"} variant="outline" onPress={copyLink}
                  icon={<MaterialCommunityIcons name={copied ? "check" : "content-copy"} size={24} color={colors.brandPrimary} />} />
                <PrimaryButton testID="referral-share" title="Outras formas de compartilhar" variant="outline" onPress={share}
                  icon={<MaterialCommunityIcons name="share-variant" size={24} color={colors.brandPrimary} />} />
                <Text style={styles.muted}>O link abre a nossa página com vídeo explicativo e o seu código já aparece para o amigo.</Text>
              </View>
              <View style={styles.card} testID="referral-credit">
                <Text style={styles.label}>Créditos ganhos por indicação</Text>
                <Text style={styles.credit}>{r.earned}</Text>
                <Text style={styles.t}>Cada crédito vale 1 Conferência do CNIS/PPP por IA.</Text>
                {r.friends.length ? r.friends.map((f: any, i: number) => (
                  <Text key={i} style={styles.t}>✔ {f.name} comprou — +1 crédito</Text>
                )) : <Text style={styles.muted}>Nenhum amigo comprou ainda.</Text>}
              </View>
              {r.can_apply ? (
                <View style={styles.card} testID="referral-apply-box">
                  <Text style={styles.label}>Foi indicado por alguém?</Text>
                  <TextInput testID="referral-apply-code" style={styles.input} value={code} onChangeText={(v) => setCode(v.toUpperCase())} autoCapitalize="characters" placeholder="Código de quem indicou" placeholderTextColor={colors.muted} />
                  <PrimaryButton testID="referral-apply" title="Usar código" variant="outline" loading={busy} onPress={apply} />
                </View>
              ) : r.referred ? <Text style={styles.muted} testID="referral-referred">Você foi indicado por um amigo. O desconto entra na sua 1ª compra de créditos da Conferência.</Text> : null}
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
  // Verde oficial do WhatsApp: cor de marca de terceiro, igual em qualquer tema.
  wa: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm, minHeight: 60, borderRadius: radius.md, backgroundColor: "#0B7A33" },
  waText: { color: "#FFFFFF", fontSize: fontSize.lg, fontWeight: "800" },
  link: { fontSize: fontSize.sm, color: colors.brandPrimary, backgroundColor: colors.surface, borderRadius: radius.sm, padding: spacing.sm },
});

/** iPhone: sem compra no app (diretriz 3.1.1 da Apple). */
export default function Referral() {
  return COMPRA_NO_APP ? <ReferralTela /> : <SemCompraIos rota="referral" titulo="Indique e ganhe" />;
}
