import { useState } from "react";
import { ActivityIndicator, Image, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import type { PurchasesPackage } from "react-native-purchases";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { rcEnabled, rcTeste, useSubscription } from "@/src/utils/revenuecat";

// pacote da loja -> plano e período (os preços vêm sempre da loja)
const PACOTES: Record<string, [string, string]> = {
  $rc_monthly: ["Básico", "Mensal"], $rc_six_month: ["Básico", "Semestral · 10% de desconto"], $rc_annual: ["Básico", "Anual · 20% de desconto"],
  intermediario_mensal: ["Intermediário", "Mensal"], intermediario_semestral: ["Intermediário", "Semestral · 10% de desconto"], intermediario_anual: ["Intermediário", "Anual · 20% de desconto"],
  pro_mensal: ["Pró", "Mensal"], pro_semestral: ["Pró", "Semestral · 10% de desconto"], pro_anual: ["Pró", "Anual · 20% de desconto"],
};
const ORDEM = Object.keys(PACOTES);
const PLANOS: [string, string][] = [["Básico", "5 créditos de IA por mês"], ["Intermediário", "10 créditos de IA por mês"], ["Pró", "20 créditos de IA por mês"]];
const rotulo = (pkg: PurchasesPackage) => (PACOTES[pkg.identifier] ? `${PACOTES[pkg.identifier][0]} · ${PACOTES[pkg.identifier][1]}` : pkg.product.title);

/** Assinatura pela App Store, com preços vindos da loja. */
export function AssinarLoja() {
  const insets = useSafeAreaInsets();
  const { offerings, isSubscribed, identityReady, purchaseIdentityError, isLoading, purchase, restore, isPurchasing, isRestoring, customerInfo } = useSubscription();
  const [conf, setConf] = useState<PurchasesPackage | null>(null);
  const [comprando, setComprando] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const pacotes = [...(offerings?.current?.availablePackages || [])].sort((a, b) => ORDEM.indexOf(a.identifier) - ORDEM.indexOf(b.identifier));
  const [plano, setPlano] = useState("Básico");
  const doPlano = pacotes.filter((p) => (PACOTES[p.identifier]?.[0] || "Básico") === plano);
  const comprar = async (pkg: PurchasesPackage) => {
    setConf(null); setMsg(null); setComprando(pkg.identifier);
    try { await purchase(pkg); setMsg({ ok: true, t: rcTeste ? "Compra simulada concluída (ambiente de teste)." : "Assinatura confirmada pela loja." }); }
    catch (e: any) {
      if (e?.userCancelled) return;
      setMsg({ ok: false, t: String(e?.message) === "identity_not_ready" ? "Entre na sua conta antes de assinar." : `Não foi possível concluir: ${e?.message || "tente de novo"}` });
    } finally { setComprando(null); }
  };
  const restaurar = async () => {
    setMsg(null);
    try { await restore(); setMsg({ ok: true, t: "Compras restauradas." }); } catch (e: any) { setMsg({ ok: false, t: `Não foi possível restaurar: ${e?.message || ""}` }); }
  };
  const ativa = customerInfo?.entitlements.active?.pro;
  // plano ativo: o pacote cujo produto está na assinatura ativa (troca de plano continua possível pela loja)
  const pkgAtivo = pacotes.find((p) => p.product.identifier === ativa?.productIdentifier || (customerInfo?.activeSubscriptions || []).includes(p.product.identifier));
  return (
    <View style={s.root}>
      <ScreenHeader title="Assinatura" />
      <ScrollView contentContainerStyle={[s.body, { paddingBottom: insets.bottom + spacing.xl }]} testID="assinar-loja">
        {rcTeste ? <Text style={s.teste} testID="assinar-loja-simulado">Ambiente de teste: as compras aqui são simuladas.</Text> : null}
        {purchaseIdentityError ? <Text style={s.err} testID="assinar-loja-identidade">Não foi possível ligar a compra à sua conta: {purchaseIdentityError}</Text> : null}
        {isSubscribed ? (
          <View style={[s.card, { borderColor: colors.success }]} testID="assinar-loja-ativa">
            <MaterialCommunityIcons name="check-circle" size={32} color={colors.success} />
            <Text style={s.t}>Assinatura ativa pela loja{pkgAtivo ? `: ${rotulo(pkgAtivo)}` : ""}</Text>
            <Text style={s.p}>Para trocar de plano, escolha outro abaixo; a loja ajusta a cobrança.</Text>
            {ativa?.expirationDate ? <Text style={s.p}>Renova em {new Date(ativa.expirationDate).toLocaleDateString("pt-BR")}.</Text> : null}
          </View>
        ) : null}
        {/* identidade visual oficial da Compra no App com a Apple (kit da Apple, BR-PT) */}
        {Platform.OS !== "android" ? <Image source={require("@/assets/images/apple-compra-no-app-preto.png")} style={s.selo} resizeMode="contain" accessibilityLabel="Compra no App com a Apple" testID="assinar-loja-selo-apple" /> : null}
        <Text style={s.lead}>Escolha o plano. Os créditos renovam todo mês e não acumulam; serviços sem IA ficam liberados.</Text>
        <View style={s.abas}>
          {PLANOS.map(([n, d]) => (
            <Pressable key={n} testID={`assinar-loja-plano-${n}`} onPress={() => setPlano(n)} style={[s.aba, plano === n && s.abaOn]} accessibilityRole="tab" accessibilityState={{ selected: plano === n }}>
              <Text style={[s.abaT, plano === n && { color: colors.onBrandPrimary }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}>{n === "Intermediário" ? "Interm." : n}</Text>
              <Text style={[s.abaD, plano === n && { color: colors.onBrandPrimary }]}>{d}</Text>
            </Pressable>
          ))}
        </View>
        {!rcEnabled ? <Text style={s.p}>A assinatura pela loja é feita no app do celular.</Text>
          : isLoading ? <ActivityIndicator color={colors.brandPrimary} />
          : !pacotes.length ? <Text style={s.p} testID="assinar-loja-indisponivel">As opções de assinatura pela loja não estão disponíveis agora. Tente de novo mais tarde.</Text>
          : !doPlano.length ? <Text style={s.p} testID="assinar-loja-plano-vazio">O plano {plano} ainda não está disponível pela loja. Tente de novo mais tarde.</Text>
          : doPlano.map((pkg) => (
            <Pressable key={pkg.identifier} testID={`assinar-loja-${pkg.identifier}`} disabled={!identityReady || isPurchasing || pkgAtivo?.identifier === pkg.identifier} onPress={() => setConf(pkg)}
              style={({ pressed }) => [s.card, s.row, pressed && { opacity: 0.85 }, (!identityReady || pkgAtivo?.identifier === pkg.identifier) && { opacity: 0.5 }]} accessibilityRole="button">
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.t}>{PACOTES[pkg.identifier]?.[1] || pkg.product.title}</Text>
                <Text style={s.p}>{pkg.product.priceString}</Text>
              </View>
              {comprando === pkg.identifier ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />}
            </Pressable>
          ))}
        {rcEnabled ? <PrimaryButton testID="assinar-loja-restaurar" title="Restaurar compras" variant="outline" loading={isRestoring} onPress={restaurar} /> : null}
        {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="assinar-loja-msg">{msg.t}</Text> : null}
        {Platform.OS === "android" ? <Text style={s.small} testID="assinar-loja-acrescimo">Pelo Google Play o valor tem acréscimo de 15%. Pelo Pix, boleto ou cartão (Asaas) vale o preço normal.</Text> : null}
        <Text style={s.small}>A assinatura renova sozinha no fim de cada período e pode ser cancelada a qualquer momento nas configurações da sua conta da loja.</Text>
      </ScrollView>
      <Modal transparent visible={!!conf} animationType="fade" onRequestClose={() => setConf(null)}>
        <View style={s.fundo}>
          <View style={s.modal} testID="assinar-loja-confirmar">
            <Text style={s.t}>Confirmar assinatura</Text>
            <Text style={s.p}>{conf ? `${rotulo(conf)}: ${conf.product.priceString}` : ""}</Text>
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
  body: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  row: { flexDirection: "row", alignItems: "center", minHeight: 72 },
  selo: { width: 264, height: 33, alignSelf: "center" },
  abas: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  aba: { flexGrow: 1, flexBasis: 96, flexShrink: 1, minHeight: 64, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center", gap: 2 },
  abaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  abaT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  abaD: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 28 },
  p: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  teste: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning },
  err: { fontSize: fontSize.base, fontWeight: "700", color: colors.error },
  fundo: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", alignItems: "center", justifyContent: "center", padding: spacing.lg },
  modal: { width: "100%", maxWidth: 420, gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surface },
});
