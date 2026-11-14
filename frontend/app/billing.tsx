import { useCallback, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export default function Billing() {
  const insets = useSafeAreaInsets();
  const [adh, setAdh] = useState<any>(null);
  useFocusEffect(useCallback(() => { api("/adhesion").then(setAdh).catch(() => {}); }, []));
  return (
    <View style={styles.root}>
      <ScreenHeader title="Pagamentos e boletos" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <View style={styles.card} testID="billing-status">
          <MaterialCommunityIcons name="cash-lock" size={48} color={colors.brandPrimary} />
          <Text style={styles.title}>Nenhum boleto por enquanto</Text>
          <Text style={styles.text}>Os boletos só são gerados depois que o INSS aprovar o seu benefício e você receber os valores atrasados.</Text>
        </View>
        {adh ? (
          <View style={styles.info}>
            <Text style={styles.infoTitle}>Seu contrato</Text>
            <Text style={styles.text}>{adh.percentage}% do valor atrasado, dividido em {adh.installments} boletos mensais.</Text>
          </View>
        ) : null}
        <Text style={styles.note}>Os boletos serão enviados pelo Asaas, por e-mail e aqui no app.</Text>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 28, textAlign: "center" },
  info: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: 4 },
  infoTitle: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  note: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
});
