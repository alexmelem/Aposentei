import { useCallback, useState } from "react";
import { ActivityIndicator, KeyboardAvoidingView, Linking, Platform, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListenButton } from "@/src/components/ListenButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useConfig } from "@/src/utils/config";
import { compraEquipe } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

type Sup = { status: string; invoice_url?: string; value: number } | null;
const STATUS: Record<string, string> = {
  aguardando_pagamento: "Aguardando o pagamento",
  pago: "Pago — nossa equipe está gerando a sua guia",
  guia_anexada: "Guia pronta em Meus documentos",
};

export default function Guia() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const price = Number(useConfig()?.price_guia_support ?? 50).toFixed(2).replace(".", ",");
  const [sup, setSup] = useState<Sup>(null);
  const [hasCpf, setHasCpf] = useState(true);
  const [cpf, setCpf] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(() => {
    api<{ support: Sup; has_cpf: boolean }>("/guia/support").then((r) => { setSup(r.support); setHasCpf(r.has_cpf); }).catch(() => setErr("Não foi possível carregar.")).finally(() => setLoading(false));
  }, []);
  useFocusEffect(load);

  const order = async () => {
    if (!hasCpf && cpf.replace(/\D/g, "").length !== 11) return setErr("Digite o seu CPF com 11 números.");
    setBusy(true); setErr(null);
    try {
      const r = await api<any>("/guia/support", { method: "POST", body: JSON.stringify({ cpf: hasCpf ? null : cpf }) });
      setSup(r);
      if (r.invoice_url) abrirPagamento(r.invoice_url);
    } catch (e: any) {
      setErr(String(e?.message || "").includes("pagamento_indisponivel") ? "Pagamento indisponível no momento. Fale com a equipe." : "Não foi possível criar o pagamento. Tente de novo.");
    } finally { setBusy(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Guia do INSS pela equipe" />
      {loading ? <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View> : (
        <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1 }}>
          <ScrollView contentContainerStyle={[styles.content, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
            <View style={styles.card}>
              <MaterialCommunityIcons name="file-document-edit" size={44} color={colors.brandPrimary} />
              <Text style={styles.h}>Nós geramos a sua guia do INSS</Text>
              <Text style={styles.t}>Nossa equipe gera a guia certa (segurada facultativa) e coloca aqui no app, em Meus documentos. Você só precisa pagar a guia antes do bebê nascer e enviar o comprovante.</Text>
              <Text style={styles.price}>R$ {price}</Text>
              <Text style={styles.small}>Pagamento por boleto, cartão ou PIX. O valor da guia do INSS é pago à parte, direto ao governo.</Text>
              <ListenButton text={`Nossa equipe gera a sua guia do INSS por ${price} reais. Você paga a guia antes do bebê nascer e envia o comprovante.`} testID="guia-listen" />
            </View>

            {sup ? (
              <View style={styles.card} testID="guia-status">
                <Text style={styles.h}>Seu pedido</Text>
                <Text style={styles.t}>{STATUS[sup.status] || sup.status}</Text>
                {compraEquipe() && sup.status === "aguardando_pagamento" && sup.invoice_url ? (
                  <PrimaryButton testID="guia-pay" title={`Abrir pagamento (R$ ${price})`} onPress={() => abrirPagamento(sup.invoice_url!)} />
                ) : null}
                {sup.status === "guia_anexada" ? <PrimaryButton testID="guia-open-docs" title="Ver a guia em Meus documentos" onPress={() => router.push("/documents")} /> : null}
              </View>
            ) : !compraEquipe() ? null : (
              <View style={styles.card}>
                {!hasCpf ? (
                  <>
                    <Text style={styles.label}>Seu CPF (para o boleto)</Text>
                    <TextInput testID="guia-cpf" style={styles.input} value={cpf} onChangeText={(v) => { setCpf(v); setErr(null); }} keyboardType="number-pad" placeholder="000.000.000-00" placeholderTextColor={colors.muted} maxLength={14} />
                  </>
                ) : null}
                {err ? <Text style={styles.err} testID="guia-error">{err}</Text> : null}
                <PrimaryButton testID="guia-order" title={`Pagar R$ ${price} e pedir a guia`} onPress={order} loading={busy}
                  icon={<MaterialCommunityIcons name="cash-check" size={26} color={colors.onBrandPrimary} />} />
              </View>
            )}
          </ScrollView>
        </KeyboardAvoidingView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  content: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  price: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.brandPrimary },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
