import { useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { openPrivacy } from "@/src/components/AiNotice";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { iaAdiado } from "@/src/utils/iaConsent";

const ITENS = [
  "Para ler documentos (CNIS, PPP, laudos, carteira) e montar análises, relatórios e respostas, o Aposentei! envia o conteúdo para serviços de inteligência artificial de terceiros: Anthropic (Claude), Google (Gemini) e OpenAI (GPT).",
  "Podem ser enviados: os documentos e fotos que você anexar, os dados que você digitar (como datas de trabalho, profissão e salários) e as suas perguntas.",
  "Os dados são usados só para gerar a análise ou a resposta que você pediu.",
  "Você pode retirar o aceite quando quiser em Conta > Uso de inteligência artificial. Sem o aceite, as análises por IA ficam desligadas; o resto do app continua funcionando.",
];

/** Aceite do envio de dados à IA, exigido antes da primeira análise (Apple, diretriz 5.1.2). */
export default function ConsentimentoIa() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, setUser } = useAuth() as any;
  const aceito = !!user?.ia_consent_at;
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const sair = () => (router.canGoBack() ? router.back() : router.replace("/(tabs)" as any));
  const aceitar = async (sim = true) => {
    setBusy(true); setErr(null);
    try { const u = await api("/me/consentimento-ia", { method: "POST", body: JSON.stringify({ aceito: sim }) }); setUser?.(u); if (!sim) iaAdiado.v = true; sair(); }
    catch { setErr("Não foi possível registrar agora. Tente de novo."); } finally { setBusy(false); }
  };
  return (
    <ScrollView style={s.root} contentContainerStyle={[s.body, { paddingTop: insets.top + spacing.xl, paddingBottom: insets.bottom + spacing.xl }]} testID="consentimento-ia">
      <MaterialCommunityIcons name="shield-check-outline" size={56} color={colors.brandPrimary} />
      <Text style={s.h}>Uso de inteligência artificial</Text>
      <Text style={s.lead}>{aceito ? "Veja como os seus dados são usados." : "Antes da primeira análise, precisamos do seu aceite."}</Text>
      {ITENS.map((t, i) => (
        <View key={i} style={s.item}>
          <MaterialCommunityIcons name="circle-small" size={28} color={colors.brandPrimary} />
          <Text style={s.p}>{t}</Text>
        </View>
      ))}
      <Text style={s.link} onPress={openPrivacy} testID="consentimento-ia-privacidade">Ler a política de privacidade</Text>
      {err ? <Text style={s.err}>{err}</Text> : null}
      {aceito ? (<>
        <Text style={s.lead} testID="consentimento-ia-dado">Você aceitou em {new Date(user.ia_consent_at).toLocaleDateString("pt-BR")}.</Text>
        <PrimaryButton testID="consentimento-ia-retirar" title="Retirar o aceite" variant="outline" onPress={() => aceitar(false)} loading={busy} />
      </>) : (<>
        <PrimaryButton testID="consentimento-ia-concordo" title="Concordo" onPress={() => aceitar(true)} loading={busy} />
        <PrimaryButton testID="consentimento-ia-agora-nao" title="Agora não" variant="outline" onPress={() => { iaAdiado.v = true; sair(); }} />
      </>)}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, lineHeight: 36 },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 26 },
  item: { flexDirection: "row", alignItems: "flex-start", gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  p: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  link: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline", paddingVertical: spacing.sm },
  err: { fontSize: fontSize.base, color: colors.error, fontWeight: "700" },
});
