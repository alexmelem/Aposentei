import { useCallback, useState } from "react";
import { ActivityIndicator, Alert, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const STATUS: Record<string, { label: string; color: string }> = {
  pendente: { label: "Recebemos! Aguardando aprovação da equipe.", color: colors.warning },
  aprovado: { label: "Publicado na nossa página. Obrigado!", color: colors.success },
  recusado: { label: "Não foi publicado. Você pode escrever de novo.", color: colors.error },
};
const ERR: Record<string, string> = {
  texto_tamanho: "Escreva pelo menos 20 letras (até 600).",
  sem_autorizacao: "Marque a autorização para publicarmos.",
  beneficio_nao_concedido: "O depoimento fica disponível depois que o benefício é concedido.",
};

/** Depoimento do cliente após o benefício concedido; só é publicado depois que a equipe aprova. */
export default function Testimonial() {
  const insets = useSafeAreaInsets();
  const [data, setData] = useState<any>(null);
  const [rating, setRating] = useState(5);
  const [text, setText] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = useCallback(() => {
    api<any>("/testimonial").then((d) => {
      setData(d);
      if (d.testimonial) { setRating(d.testimonial.rating); setText(d.testimonial.text); }
    }).catch(() => setMsg({ ok: false, text: "Não foi possível carregar agora." }));
  }, []);
  useFocusEffect(load);

  const send = async () => {
    if (text.trim().length < 20) return setMsg({ ok: false, text: ERR.texto_tamanho });
    if (!consent) return setMsg({ ok: false, text: ERR.sem_autorizacao });
    setBusy(true); setMsg(null);
    try {
      await api("/testimonial", { method: "POST", body: JSON.stringify({ rating, text, consent }) });
      setMsg({ ok: true, text: "Obrigado! A equipe vai conferir e publicar." }); setConsent(false); load();
    } catch (e: any) { setMsg({ ok: false, text: ERR[e.message] || "Não foi possível enviar." }); }
    finally { setBusy(false); }
  };

  const remove = async () => {
    setBusy(true); setMsg(null);
    try { await api("/testimonial", { method: "DELETE" }); setText(""); setRating(5); setMsg({ ok: true, text: "Depoimento retirado." }); load(); }
    catch { setMsg({ ok: false, text: "Não foi possível retirar agora." }); }
    finally { setBusy(false); }
  };

  const confirmRemove = () => {
    const q = "Retirar o seu depoimento da nossa página?";
    if (Platform.OS === "web") { if (window.confirm(q)) remove(); return; }
    Alert.alert("Retirar depoimento", q, [{ text: "Cancelar", style: "cancel" }, { text: "Retirar", style: "destructive", onPress: remove }]);
  };

  const st = data?.testimonial ? STATUS[data.testimonial.status] : null;

  return (
    <View style={styles.root}>
      <ScreenHeader title="Conte sua história" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {!data ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : !data.eligible ? (
            <Text style={styles.t} testID="testimonial-not-eligible">O depoimento fica disponível depois que o seu benefício for concedido.</Text>
          ) : (
            <>
              <View style={styles.hero}>
                <MaterialCommunityIcons name="star-circle" size={48} color={colors.brandPrimary} />
                <Text style={styles.big}>Seu benefício saiu! 🎉</Text>
                <Text style={styles.t}>Conte como foi. A sua história ajuda outras pessoas a buscarem o direito delas.</Text>
              </View>
              {st ? <Text style={[styles.status, { color: st.color, borderColor: st.color }]} testID="testimonial-status">{st.label}</Text> : null}
              <Text style={styles.label}>Sua nota</Text>
              <View style={styles.stars}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <Pressable key={n} testID={`testimonial-star-${n}`} onPress={() => setRating(n)} style={styles.star} accessibilityRole="button" accessibilityLabel={`${n} estrela(s)`}>
                    <MaterialCommunityIcons name={n <= rating ? "star" : "star-outline"} size={44} color={colors.accent} />
                  </Pressable>
                ))}
              </View>
              <Text style={styles.label}>Seu depoimento</Text>
              <TextInput testID="testimonial-text" style={styles.input} value={text} onChangeText={(v) => { setText(v); setMsg(null); }} multiline maxLength={600}
                placeholder="Ex.: Consegui minha aposentadoria sem sair de casa. A equipe me ajudou em tudo." placeholderTextColor={colors.muted} />
              <Text style={styles.muted}>{text.trim().length}/600</Text>
              <Pressable testID="testimonial-consent" onPress={() => { setConsent(!consent); setMsg(null); }} style={styles.consent} accessibilityRole="checkbox" accessibilityState={{ checked: consent }}>
                <MaterialCommunityIcons name={consent ? "checkbox-marked" : "checkbox-blank-outline"} size={32} color={colors.brandPrimary} />
                <Text style={[styles.t, { flex: 1 }]}>Autorizo publicar este depoimento com o meu nome completo, cidade e benefício na página de divulgação do INSS Fácil. Posso pedir para retirar quando quiser.</Text>
              </Pressable>
              <PrimaryButton testID="testimonial-send" title={data.testimonial ? "Enviar de novo" : "Enviar depoimento"} loading={busy} onPress={send} />
              {data.testimonial?.status === "aprovado" ? <Text style={styles.muted}>Ao enviar de novo, o depoimento sai da página até a equipe aprovar a nova versão.</Text> : null}
              {data.testimonial ? <PrimaryButton testID="testimonial-delete" title="Retirar meu depoimento" variant="outline" disabled={busy} onPress={confirmRemove} /> : null}
            </>
          )}
          {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="testimonial-msg">{msg.text}</Text> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  hero: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  big: { fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface, textAlign: "center" },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  stars: { flexDirection: "row", gap: spacing.xs },
  star: { width: 52, height: 52, alignItems: "center", justifyContent: "center" },
  input: { minHeight: 140, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface, textAlignVertical: "top" },
  muted: { fontSize: fontSize.sm, color: colors.muted, textAlign: "right" },
  consent: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start", padding: spacing.sm, minHeight: 48 },
  status: { fontSize: fontSize.base, fontWeight: "800", borderWidth: 2, borderRadius: radius.md, padding: spacing.sm, textAlign: "center" },
  msg: { fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
});
