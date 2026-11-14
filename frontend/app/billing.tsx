import { useCallback, useState } from "react";
import { Linking, ScrollView, StyleSheet, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

export default function Billing() {
  const insets = useSafeAreaInsets();
  const [adh, setAdh] = useState<any>(null);
  const [bill, setBill] = useState<any>(null);
  const [copied, setCopied] = useState<string | null>(null);
  useFocusEffect(useCallback(() => {
    api("/adhesion").then(setAdh).catch(() => {});
    api("/billing").then(setBill).catch(() => {});
  }, []));
  const copyPix = async (id: string) => {
    try { const r = await api<any>(`/billing/${id}/pix`); if (r.payload) { await Clipboard.setStringAsync(r.payload); setCopied(id); } } catch {}
  };
  if (bill?.payments?.length) {
    return (
      <View style={styles.root}>
        <ScreenHeader title="Pagamentos e boletos" />
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
          <View style={styles.info} testID="billing-summary">
            <Text style={styles.infoTitle}>Parabéns! Seu benefício foi aprovado.</Text>
            <Text style={styles.text}>Total: R$ {bill.total.toFixed(2)} em {bill.payments.length} boletos.</Text>
          </View>
          {bill.payments.map((p: any) => (
            <View key={p.asaas_payment_id} style={styles.pay} testID={`billing-payment-${p.installment_number}`}>
              <Text style={styles.infoTitle}>Parcela {p.installment_number} — R$ {Number(p.value).toFixed(2)}</Text>
              <Text style={styles.text}>Vence em {p.due_date?.split("-").reverse().join("/")} · {p.status === "RECEIVED" || p.status === "CONFIRMED" ? "Pago" : "Em aberto"}</Text>
              {p.bank_slip_url ? <PrimaryButton testID={`billing-open-${p.installment_number}`} title="Abrir boleto" onPress={() => Linking.openURL(p.bank_slip_url)} /> : null}
              <PrimaryButton testID={`billing-pix-${p.installment_number}`} title={copied === p.asaas_payment_id ? "Código PIX copiado!" : "Copiar código PIX"} variant="outline" onPress={() => copyPix(p.asaas_payment_id)} />
            </View>
          ))}
        </ScrollView>
      </View>
    );
  }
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
  pay: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  note: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
});
