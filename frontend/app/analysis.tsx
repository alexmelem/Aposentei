import { useCallback, useState } from "react";
import { AiNotice } from "@/src/components/AiNotice";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { OfertasPagas } from "@/src/components/home/OfertasPagas";
import { TempoConferido } from "@/src/components/conferencia/TempoConferido";
import { ListenButton } from "@/src/components/ListenButton";
import { planName } from "@/src/utils/config";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PreviewNotice } from "@/src/components/PreviewNotice";
import { ReportAnswer } from "@/src/components/ReportAnswer";

/** Resultado salvo da análise: o cliente consulta e pode mudar de ideia sobre a contratação. */
export default function Analysis() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<any[] | null>(null);
  const [adh, setAdh] = useState<any>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  useFocusEffect(useCallback(() => {
    api<any[]>("/triage/history").then(setRows).catch(() => setRows([]));
    api("/adhesion").then(setAdh).catch(() => {});
  }, []));

  if (!rows) return <View style={styles.root}><ScreenHeader title="Minha análise" /><ActivityIndicator style={{ marginTop: spacing.xl }} size="large" color={colors.brandPrimary} /></View>;
  const last = rows[0];

  return (
    <View style={styles.root}>
      <ScreenHeader title="Minha análise" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <AiNotice />
        <PreviewNotice testID="analysis-preview-notice" />
        {!last ? (
          <View style={styles.card} testID="analysis-empty">
            <Text style={styles.text}>Você ainda não fez a análise.</Text>
            <PrimaryButton testID="analysis-start" title="Fazer minha análise" onPress={() => router.replace("/(onboarding)/quiz")} />
          </View>
        ) : (
          <>
            <View style={[styles.result, !last.positive && { backgroundColor: colors.surfaceSecondary }]} testID="analysis-result">
              <MaterialCommunityIcons name={last.positive ? "star-circle" : "information"} size={48} color={last.positive ? colors.onBrandPrimary : colors.brandPrimary} />
              <Text style={[styles.resultLabel, !last.positive && { color: colors.muted }]}>{last.positive ? "Análise preliminar: está de acordo com as regras de" : "Análise preliminar: ainda não cumpre as regras de"}</Text>
              <Text style={[styles.resultTitle, !last.positive && { color: colors.onSurface }]} testID="analysis-benefit">{last.benefit_name || "Precisamos de mais informações"}</Text>
              <Text style={[styles.date, !last.positive && { color: colors.muted }]}>Feita em {new Date(last.created_at).toLocaleDateString("pt-BR")}</Text>
            </View>
            {last.ai_explanation ? (
              <View style={styles.card}>
                <Text style={styles.h}>Por quê?</Text>
                <Text style={styles.text}>{last.ai_explanation}</Text>
                <ListenButton text={`${last.benefit_name || ""}. ${last.ai_explanation}`} testID="analysis-listen" />
                <ReportAnswer screen="Minha análise" content={last.ai_explanation} testID="analysis-report" />
              </View>
            ) : null}

            <PrimaryButton testID="analysis-guia-meuinss" title="Como dar entrada no Meu INSS" variant="outline" onPress={() => router.push("/govbr")}
              icon={<MaterialCommunityIcons name="map-marker-path" size={26} color={colors.brandPrimary} />} />
            <TempoConferido testID="analysis-tempo" />
            <OfertasPagas slugs={last.positive ? ["simulacao-beneficio", "relatorio-caso", "pagamento-nao-recebido"] : ["simulacao-beneficio", "relatorio-caso", "recurso-negativa"]} testID="analysis-ofertas" />

            {adh ? (
              <View style={styles.card} testID="analysis-plan">
                <Text style={styles.h}>Seu plano: {planName(adh)}</Text>
              </View>
            ) : null}

            {last.qa?.length ? (
              <View style={styles.card} testID="analysis-answers">
                <Text style={styles.h}>Suas respostas</Text>
                {last.qa.map((x: any, i: number) => (
                  <View key={i} style={styles.qa}>
                    <Text style={styles.q}>{x.q}</Text>
                    <Text style={styles.a}>{String(x.a).replace(/^sim$/i, "Sim").replace(/^nao$/i, "Não").replace(/^nao_sei$/i, "Não sei")}</Text>
                  </View>
                ))}
              </View>
            ) : null}

            <PrimaryButton testID="analysis-new" title="Fazer nova análise" variant="secondary" onPress={() => router.push("/(onboarding)/quiz")}
              icon={<MaterialCommunityIcons name="refresh" size={24} color={colors.onBrandSecondary} />} />
            {rows.length > 1 ? null : <Text style={styles.hint}>Ao fazer uma nova análise, esta continua salva.</Text>}

            {rows.length > 1 ? (
              <View style={styles.card} testID="analysis-history">
                <Text style={styles.h}>Análises anteriores</Text>
                {rows.slice(1).map((r: any) => (
                  <Pressable key={r.triage_id} style={styles.qa} testID={`analysis-history-${r.triage_id}`} onPress={() => setOpenId(openId === r.triage_id ? null : r.triage_id)} accessibilityRole="button">
                    <Text style={styles.q}>{new Date(r.created_at).toLocaleDateString("pt-BR")} · {openId === r.triage_id ? "toque para fechar" : "toque para ver"}</Text>
                    <Text style={styles.a}>{r.benefit_name || "Precisamos de mais informações"}</Text>
                    {openId === r.triage_id && r.ai_explanation ? <Text style={styles.text}>{r.ai_explanation}</Text> : null}
                    {openId === r.triage_id && r.ai_explanation ? <ReportAnswer screen="Histórico de análises" content={r.ai_explanation} testID={`analysis-history-report-${r.triage_id}`} /> : null}
                  </Pressable>
                ))}
              </View>
            ) : null}
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  result: { alignItems: "center", gap: 6, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  resultLabel: { color: colors.brandTertiary, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
  resultTitle: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "900", textAlign: "center" },
  date: { color: colors.brandTertiary, fontSize: fontSize.sm },
  hint: { color: colors.muted, fontSize: fontSize.sm, textAlign: "center" },
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "flex-start" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  qa: { gap: 2, alignSelf: "stretch", borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  q: { fontSize: fontSize.base, color: colors.onSurface },
  a: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});
