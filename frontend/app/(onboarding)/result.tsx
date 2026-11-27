import { useEffect, useState } from "react";
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ListenButton } from "@/src/components/ListenButton";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { MedicalCard, MEDICAL_BENEFITS } from "@/src/components/MedicalCard";
import { PlanChooser } from "@/src/components/PlanChooser";
import { AskBox } from "@/src/components/AskBox";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { streamSSE } from "@/src/utils/stream";
import { PreviewNotice } from "@/src/components/PreviewNotice";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { CnisPppGuide } from "@/src/components/CnisPppGuide";

export default function Result() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [triage, setTriage] = useState<any>(null);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const t = await api("/triage/latest");
        if (!alive) return;
        setTriage(t);
        await streamSSE("/ai/triage-analysis", {}, (d) => alive && setText((p) => p + d));
      } catch { setError("Não foi possível gerar a orientação agora."); }
      finally { alive && setLoading(false); }
    })();
    return () => { alive = false; };
  }, []);

  const clean = text.replace(/\*\*/g, "").replace(/^#+\s*/gm, "");

  const isRetire = String(triage?.recommended_benefit || "").startsWith("aposentadoria");

  return (
    <View style={styles.root}>
      <ScreenHeader title="Seu resultado" onBack={() => router.replace("/(tabs)")} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
        <View style={[styles.benefit, triage && triage.eligible === false && { backgroundColor: colors.surfaceInverse }]} testID="result-benefit">
          <MaterialCommunityIcons name={triage && triage.eligible === false ? "information" : "star-circle"} size={40} color={colors.onBrandPrimary} />
          <View style={{ flex: 1 }}>
            <Text style={styles.benefitLabel}>{triage && triage.eligible === false ? "Resultado da análise (ainda sem direito)" : "Benefício indicado"}</Text>
            <Text style={styles.benefitName}>{triage?.benefit_name || (triage ? "Precisamos conversar melhor" : "...")}</Text>
          </View>
        </View>

        <View style={styles.card}>
          <View style={styles.cardHead}>
            <Text style={styles.cardTitle}>Orientação</Text>
            {!loading && clean ? <ListenButton text={clean} testID="result-listen" /> : null}
          </View>
          {clean ? <Text style={styles.body} testID="result-text">{clean}</Text> : null}
          {!loading && clean ? <ReportAnswer screen="Resultado da análise" content={clean} testID="result-report" /> : null}
          {loading && !clean ? <View style={styles.loadingRow}><ActivityIndicator color={colors.brandPrimary} /><Text style={styles.body}>Analisando suas respostas...</Text></View> : null}
          {error ? <Text style={styles.err}>{error}</Text> : null}
        </View>

        {!loading && clean ? <AskBox context={clean} testID="result-ask" /> : null}
        <PreviewNotice testID="result-preview-notice" />

        {triage?.recommended_benefit === "aposentadoria_tempo" || (triage?.eligible === false && String(triage?.recommended_benefit || "").startsWith("aposentadoria")) || (triage?.answers as any)?.trabalhou_com_carteira || Number((triage?.answers as any)?.anos_contribuicao) > 0 ? (
          <View style={styles.cnis} testID="result-cnis">
            <Text style={styles.cardTitle}>{isRetire ? (triage?.eligible === false ? "Quando vou me aposentar?" : "Próximo passo: seu CNIS") : "Anexe o seu CNIS"}</Text>
            <Text style={styles.body}>{!isRetire ? "Você informou que já trabalhou ou contribuiu para o INSS. Anexe o seu CNIS (extrato do INSS) para conferirmos o seu tempo de contribuição." : triage?.eligible === false ? "Envie o seu CNIS (extrato do INSS) e veja a data provável em que você vai conseguir se aposentar. Se quiser, já deixa o pedido contratado para esse dia." : "Para calcular seu tempo de contribuição e a melhor regra de aposentadoria, envie o seu CNIS (extrato do INSS)."}</Text>
            <PrimaryButton testID="result-go-cnis" title="Enviar meu CNIS" onPress={() => router.push("/cnis")}
              icon={<MaterialCommunityIcons name="file-upload" size={26} color={colors.onBrandPrimary} />} />
            <PrimaryButton testID="result-cnis-help" title="Não sei emitir este documento" variant="outline" onPress={() => router.push({ pathname: "/cnis", params: { apoio: "1" } })}
              icon={<MaterialCommunityIcons name="help-circle" size={26} color={colors.brandPrimary} />} />
          </View>
        ) : null}

        {MEDICAL_BENEFITS.includes(String(triage?.recommended_benefit || "")) ? <MedicalCard testID="result-medical" /> : null}

        <CnisPppGuide testID="result-cnis-ppp" />
        <PlanChooser />
      </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  benefit: { flexDirection: "row", gap: spacing.md, alignItems: "center", backgroundColor: colors.brandPrimary, padding: spacing.lg, borderRadius: radius.lg },
  benefitLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "600" },
  benefitName: { color: colors.onBrandPrimary, fontSize: fontSize.lg, fontWeight: "800" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  cardHead: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  cardTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 28 },
  loadingRow: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600" },
  note: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  cnis: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, gap: spacing.sm },
});
