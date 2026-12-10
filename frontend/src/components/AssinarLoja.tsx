import { useState } from "react";
import { ActivityIndicator, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import type { PurchasesPackage } from "react-native-purchases";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PagarNoSite } from "@/src/components/PagarNoSite";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { rcEnabled, rcTeste, useSubscription } from "@/src/utils/revenuecat";

const PERIODO: Record<string, string> = { $rc_monthly: "Mensal", $rc_six_month: "Semestral · 10% de desconto", $rc_annual: "Anual · 20% de desconto" };
const ORDEM = ["$rc_monthly", "$rc_six_month", "$rc_annual"];

/** Assinatura pela App Store / Google Play, com preços vindos da loja. */
export function AssinarLoja() {
  const insets = useSafeAreaInsets();
  const { offerings, isSubscribed, identityReady, purchaseIdentityError, isLoading, purchase, restore, isPurchasing, isRestoring, customerInfo } = useSubscription();
  const [conf, setConf] = useState<PurchasesPackage | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const pacotes = [...(offerings?.current?.availablePackages || [])].sort((a, b) => ORDEM.indexOf(a.identifier) - ORDEM.indexOf(b.identifier));
  const comprar = async (pkg: PurchasesPackage) => {
    setConf(null); setMsg(null);
    try { await purchase(pkg); setMsg({ ok: true, t: rcTeste ? "Compra simulada concluída (ambiente de teste)." : "Assinatura confirmada pela loja." }); }
    catch (e: any) {
      if (e?.userCancelled) return;
      setMsg({ ok: false, t: String(e?.message) === "identity_not_ready" ? "Entre na sua conta antes de assinar." : `Não foi possível concluir: ${e?.message || "tente de novo"}` });
    }
  };
  const restaurar = async () => {
    setMsg(null);
    try { await restore(); setMsg({ ok: true, t: "Compras restauradas." }); } catch (e: any) { setMsg({ ok: false, t: `Não foi possível restaurar: ${e?.message || ""}` }); }
  };
  const ativa = customerInfo?.entitlements.active?.pro;
  return (
    <View style={s.root}>
      <ScreenHeader title="Assinatura" />
      <ScrollView contentContainerStyle={[s.body, { paddingBottom: insets.bottom + spacing.xl }]} testID="assinar-loja">
        {rcTeste ? <Text style={s.teste} testID="assinar-loja-simulado">Ambiente de teste: as compras aqui são simuladas.</Text> : null}
        {purchaseIdentityError ? <Text style={s.err} testID="assinar-loja-identidade">Não foi possível ligar a compra à sua conta: {purchaseIdentityError}</Text> : null}
        {isSubscribed ? (
          <View style={[s.card, { borderColor: colors.success }]} testID="assinar-loja-ativa">
            <MaterialCommunityIcons name="check-circle" size={32} color={colors.success} />
            <Text style={s.t}>Assinatura ativa pela loja</Text>
            {ativa?.expirationDate ? <Text style={s.p}>Renova em {new Date(ativa.expirationDate).toLocaleDateString("pt-BR")}.</Text> : null}
          </View>
        ) : null}
        <Text style={s.lead}>Plano Básico: 5 créditos de IA por mês, renovados todo mês. Serviços sem IA ficam liberados.</Text>
        {!rcEnabled ? <Text style={s.p}>A assinatura pela loja é feita no app do celular.</Text>
          : isLoading ? <ActivityIndicator color={colors.brandPrimary} />
          : !pacotes.length ? <Text style={s.p} testID="assinar-loja-indisponivel">As opções de assinatura pela loja não estão disponíveis agora. Tente de novo mais tarde{Platform.OS === "ios" ? " ou contrate pelo site, abaixo" : ""}.</Text>
          : pacotes.map((pkg) => (
            <Pressable key={pkg.identifier} testID={`assinar-loja-${pkg.identifier}`} disabled={!identityReady || isPurchasing || isSubscribed} onPress={() => setConf(pkg)}
              style={({ pressed }) => [s.card, s.row, pressed && { opacity: 0.85 }, (!identityReady || isSubscribed) && { opacity: 0.5 }]} accessibilityRole="button">
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.t}>{PERIODO[pkg.identifier] || pkg.product.title}</Text>
                <Text style={s.p}>{pkg.product.priceString}</Text>
              </View>
              {isPurchasing && conf === null ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />}
            </Pressable>
          ))}
        {rcEnabled ? <PrimaryButton testID="assinar-loja-restaurar" title="Restaurar compras" variant="outline" loading={isRestoring} onPress={restaurar} /> : null}
        {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="assinar-loja-msg">{msg.t}</Text> : null}
        {Platform.OS === "ios" ? (
          <PagarNoSite testID="assinar-loja-site" texto="Pela App Store está disponível só o plano Básico. Os planos Intermediário e Pró, os créditos adicionais, os usuários extras e o pagamento por Pix ou boleto não estão disponíveis pela loja: contrate pelo site do Aposentei!." />
        ) : null}
        <Text style={s.small}>A assinatura renova sozinha no fim de cada período e pode ser cancelada a qualquer momento nas configurações da sua conta da loja.</Text>
      </ScrollView>
      <Modal transparent visible={!!conf} animationType="fade" onRequestClose={() => setConf(null)}>
        <View style={s.fundo}>
          <View style={s.modal} testID="assinar-loja-confirmar">
            <Text style={s.t}>Confirmar assinatura</Text>
            <Text style={s.p}>{conf ? `${PERIODO[conf.identifier] || conf.product.title}: ${conf.product.priceString}` : ""}</Text>
            {rcTeste ? <Text style={s.teste}>Compra simulada (ambiente de teste).</Text> : null}
            <PrimaryButton testID="assinar-loja-confirmar-sim" title="Assinar" onPress={() => conf && comprar(conf)} loading={isPurchasing} />
            <PrimaryButton testID="assinar-loja-confirmar-nao" title="Cancelar" variant="outline" onPress={() => setConf(null)} />
          </View>
        </View>
      </Modal>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: 720, alignSelf: "center" },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", minHeight: 72 },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 28 },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  teste: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning },
  err: { fontSize: fontSize.base, fontWeight: "700", color: colors.error },
  fundo: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", alignItems: "center", justifyContent: "center", padding: spacing.lg },
  modal: { width: "100%", maxWidth: 420, gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surface },
});
