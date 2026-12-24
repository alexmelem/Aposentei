import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const ERR: Record<string, string> = {
  ia_nao_contratada: "Escolha um plano para conversar com a IA (incluída em todos os planos, 1 crédito por pergunta).",
  franquia_esgotada: "As conversas do mês acabaram. Elas voltam no próximo ciclo.",
  ia_indisponivel: "A IA não respondeu agora. A conversa não foi descontada; tente de novo.",
};

/** Adicional de IA: o profissional conversa, e a IA indica e abre o serviço certo do perfil. */
export default function AssistenteIa() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<any[] | null>(null);
  const [resto, setResto] = useState<number | null>(null);
  const [txt, setTxt] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const ref = useRef<ScrollView>(null);
  useFocusEffect(useCallback(() => {
    api<any>("/office/ai/history").then((r) => { setRows(r.historico || []); setResto(r.franquia?.restante ?? null); }).catch(() => setRows([]));
  }, []));
  const enviar = async () => {
    const q = txt.trim();
    if (q.length < 3 || busy) return;
    setBusy(true); setErr(null);
    try {
      const r = await api<any>("/office/ai/ask", { method: "POST", body: JSON.stringify({ pergunta: q }) });
      setRows((x) => [...(x || []), r]); setTxt(""); setResto((n) => (n == null ? n : n - 1));
      setTimeout(() => ref.current?.scrollToEnd({ animated: true }), 100);
    } catch (e: any) { setErr(ERR[String(e?.message || "")] || "Não foi possível enviar agora."); } finally { setBusy(false); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Assistente de IA" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView ref={ref} contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled" onContentSizeChange={() => ref.current?.scrollToEnd({ animated: false })}>
          <Text style={s.small}>Diga o que precisa fazer no caso do cliente. A IA indica o serviço e os documentos, e você abre o serviço daqui.{resto != null ? ` Restam ${resto} conversas no mês.` : ""}</Text>
          {rows === null ? <ActivityIndicator color={colors.brandPrimary} /> : rows.map((r, i) => (
            <View key={i} style={{ gap: spacing.xs }}>
              <View style={[s.bolha, s.eu]}><Text style={s.euT}>{r.pergunta}</Text></View>
              <View style={[s.bolha, s.ia]} testID={`assistente-resp-${i}`}>
                <Text style={s.iaT}>{r.resposta}</Text>
                {(r.servicos || []).map((x: any) => (
                  <Pressable key={x.slug} testID={`assistente-servico-${x.slug}`} onPress={() => router.push(`/espaco-servico/${x.slug}` as any)} style={s.svc} accessibilityRole="button">
                    <Text style={s.svcT}>Abrir: {x.nome}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
          ))}
          {err ? <Text style={s.err} testID="assistente-erro">{err}</Text> : null}
        </ScrollView>
        <View style={[s.bar, { paddingBottom: insets.bottom + spacing.sm }]}>
          <TextInput testID="assistente-input" value={txt} onChangeText={setTxt} placeholder="Ex.: cliente com PPP de ruído, quero ver tempo especial" placeholderTextColor={colors.muted}
            style={s.input} multiline maxLength={2000} />
          <Pressable testID="assistente-enviar" onPress={enviar} disabled={busy || txt.trim().length < 3} style={[s.send, (busy || txt.trim().length < 3) && { opacity: 0.5 }]} accessibilityRole="button" accessibilityLabel="Enviar">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.sendT}>Enviar</Text>}
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: "100%", alignSelf: "center" },
  small: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  bolha: { padding: spacing.md, borderRadius: radius.md, maxWidth: "92%", gap: spacing.sm },
  eu: { alignSelf: "flex-end", backgroundColor: colors.brandPrimary },
  euT: { fontSize: fontSize.base, color: colors.onBrandPrimary, lineHeight: 22 },
  ia: { alignSelf: "flex-start", backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  iaT: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 22 },
  svc: { minHeight: 44, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center", paddingHorizontal: spacing.md, backgroundColor: colors.surface },
  svcT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  err: { fontSize: fontSize.sm, color: colors.error },
  bar: { flexDirection: "row", gap: spacing.sm, paddingHorizontal: spacing.md, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface },
  input: { flex: 1, minHeight: 48, maxHeight: 120, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
  send: { minWidth: 80, minHeight: 48, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  sendT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
