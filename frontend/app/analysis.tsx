import { useCallback, useState } from "react";
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { NoPayBubble } from "@/src/components/NoPayBubble";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Resultado salvo da análise: o cliente consulta e pode mudar de ideia sobre a contratação. */
export default function Analysis() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [rows, setRows] = useState<any[] | null>(null);
  const [adh, setAdh] = useState<any>(null);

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
        {!last ? (
          <View style={styles.card} testID="analysis-empty">
            <Text style={styles.text}>Você ainda não fez a análise.</Text>
            <PrimaryButton testID="analysis-start" title="Fazer minha análise" onPress={() => router.replace("/(onboarding)/quiz")} />
          </View>
        ) : (
          <>
            <View style={[styles.result, !last.positive && { backgroundColor: colors.surfaceSecondary }]} testID="analysis-result">
              <MaterialCommunityIcons name={last.positive ? "star-circle" : "information"} size={48} color={last.positive ? colors.onBrandPrimary : colors.brandPrimary} />
              <Text style={[styles.resultLabel, !last.positive && { color: colors.muted }]}>{last.positive ? "Boa notícia! Você pode ter direito a:" : "Resultado da sua análise"}</Text>
              <Text style={[styles.resultTitle, !last.positive && { color: colors.onSurface }]} testID="analysis-benefit">{last.benefit_name || "Precisamos de mais informações"}</Text>
              <Text style={[styles.date, !last.positive && { color: colors.muted }]}>Feita em {new Date(last.created_at).toLocaleDateString("pt-BR")}</Text>
            </View>
            {last.ai_explanation ? (
              <View style={styles.card}>
                <Text style={styles.h}>Por quê?</Text>
                <Text style={styles.text}>{last.ai_explanation}</Text>
                <ListenButton text={`${last.benefit_name || ""}. ${last.ai_explanation}`} testID="analysis-listen" />
              </View>
            ) : null}

            {adh ? (
              <View style={styles.card} testID="analysis-plan">
                <Text style={styles.h}>Seu plano: {adh.with_lawyer ? "Apoio Jurídico Completo" : "Uso Guiado do App"}</Text>
                {!adh.with_lawyer ? <PrimaryButton testID="analysis-upgrade" title="Quero o Apoio Jurídico" variant="outline" onPress={() => router.push({ pathname: "/(onboarding)/adhesion", params: { lawyer: "1" } })} /> : null}
              </View>
            ) : (
              <>
                <NoPayBubble testID="analysis-no-pay" />
                <Text style={styles.h}>Mudou de ideia? Ainda dá tempo!</Text>
                <PrimaryButton testID="analysis-hire" title="Quero a ajuda do App" onPress={() => router.push("/(onboarding)/how-it-works")}
                  icon={<MaterialCommunityIcons name="hand-heart" size={26} color={colors.onBrandPrimary} />} />
                <PrimaryButton testID="analysis-self" title="Ver passo a passo para fazer sozinho" variant="outline" onPress={() => router.push("/govbr")} />
              </>
            )}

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
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm, alignItems: "flex-start" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  qa: { gap: 2, alignSelf: "stretch", borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  q: { fontSize: fontSize.base, color: colors.onSurface },
  a: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});
